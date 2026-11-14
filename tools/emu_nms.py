#!/usr/bin/env python3
"""Run NMS.exe functions in a Unicorn x86-64 emulator against a live snapshot.

Code comes from the PE file; every rw page (image .data/.bss and heap) is loaded
lazily from a decompressed snapshot (`rw.raw` + `index.json` written by the
live capture). This gives an exact offline oracle for game functions whose
inputs are runtime state, e.g. the galaxy region generator FUN_141391480.

Usage (needs unicorn: `uv run --no-project --with unicorn python tools/emu_nms.py ...`):
    emu_nms.py EXE SNAPDIR region-count 0xa300fc164930 [...]
    emu_nms.py EXE SNAPDIR ship-name 0xF69A262062476CDC[:TYPE] [...]
Wrapper with a memory cap: tools/emu.sh (same arguments).
"""
import bisect
import json
import mmap
import struct
import sys
from pathlib import Path

from collections import deque
import math
from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_64, UC_HOOK_MEM_UNMAPPED, UC_HOOK_BLOCK, UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                               UC_X86_REG_R9, UC_X86_REG_RIP, UC_X86_REG_RAX, UC_X86_REG_GS_BASE,
                               UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pe_reader import PE  # noqa: E402

PAGE = 0x1000
STACK = 0x7ff000000000
STACK_SIZE = 0x200000
SCRATCH = 0x7ff100000000
SCRATCH_SIZE = 0x4000000
TEB = 0x7ff200000000
RET_MAGIC = 0x7ff300000000

STUBS = 0x7ff400000000


def _f(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _f32(bits):
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def _f64(bits):
    return struct.unpack("<d", struct.pack("<Q", bits & 0xFFFFFFFFFFFFFFFF))[0]


def _safe(fn):
    def g(*a):
        try:
            return fn(*a)
        except (ValueError, OverflowError, ZeroDivisionError):
            return float("nan")
    return g


# float (f) and double (d) CRT maths, by import name
MATH_F = {"floorf": math.floor, "ceilf": math.ceil, "sqrtf": math.sqrt, "roundf": lambda x: math.floor(abs(x) + 0.5) * (1 if x >= 0 else -1),
          "sinf": math.sin, "cosf": math.cos, "tanf": math.tan, "expf": math.exp, "logf": math.log,
          "log10f": math.log10, "atanf": math.atan, "acosf": math.acos, "asinf": math.asin}
MATH_F2 = {"powf": math.pow, "atan2f": math.atan2, "fmodf": math.fmod}
MATH_D = {"floor": math.floor, "sqrt": math.sqrt, "cos": math.cos, "exp": math.exp, "log": math.log,
          "log10": math.log10, "log2": math.log2}
MATH_D2 = {"pow": math.pow}


def _wstr(e, va, text):
    e.mwrite(va, text.encode("latin1", "replace") + b"\0")


def _cmp(a, b):
    return (a > b) - (a < b)


def _find(e, hay_va, needle, last=False):
    hay = e.cstr(hay_va)
    i = hay.rfind(needle) if last else hay.find(needle)
    return hay_va + i if i >= 0 else 0


# CRT string functions by import name: f(emu, rcx, rdx, r8)
STR_FUNCS = {
    "strcpy": lambda e, a, b, n: (_wstr(e, a, e.cstr(b)), e._ret(rax=a)),
    "strncpy": lambda e, a, b, n: (e.mwrite(a, e.cstr(b).encode("latin1")[:n].ljust(n, b"\0")) if n else None, e._ret(rax=a)),
    "strcat": lambda e, a, b, n: (_wstr(e, a, e.cstr(a) + e.cstr(b)), e._ret(rax=a)),
    "strncat": lambda e, a, b, n: (_wstr(e, a, e.cstr(a) + e.cstr(b)[:n]), e._ret(rax=a)),
    "strcmp": lambda e, a, b, n: e._ret(rax=_cmp(e.cstr(a), e.cstr(b))),
    "strncmp": lambda e, a, b, n: e._ret(rax=_cmp(e.cstr(a)[:n], e.cstr(b)[:n])),
    "_stricmp": lambda e, a, b, n: e._ret(rax=_cmp(e.cstr(a).lower(), e.cstr(b).lower())),
    "_strnicmp": lambda e, a, b, n: e._ret(rax=_cmp(e.cstr(a)[:n].lower(), e.cstr(b)[:n].lower())),
    "strstr": lambda e, a, b, n: e._ret(rax=_find(e, a, e.cstr(b))),
    "strchr": lambda e, a, b, n: e._ret(rax=_find(e, a, chr(b & 0xFF))),
    "strrchr": lambda e, a, b, n: e._ret(rax=_find(e, a, chr(b & 0xFF), last=True)),
    "toupper": lambda e, a, b, n: e._ret(rax=ord(chr(a & 0xFF).upper()) if a < 128 else a),
    "tolower": lambda e, a, b, n: e._ret(rax=ord(chr(a & 0xFF).lower()) if a < 128 else a),
    "isalpha": lambda e, a, b, n: e._ret(rax=int(a < 128 and chr(a).isalpha())),
    "isdigit": lambda e, a, b, n: e._ret(rax=int(a < 128 and chr(a).isdigit())),
    "isspace": lambda e, a, b, n: e._ret(rax=int(a < 128 and chr(a).isspace())),
    "isupper": lambda e, a, b, n: e._ret(rax=int(a < 128 and chr(a).isupper())),
    "islower": lambda e, a, b, n: e._ret(rax=int(a < 128 and chr(a).islower())),
    "isalnum": lambda e, a, b, n: e._ret(rax=int(a < 128 and chr(a).isalnum())),
}


class Emu:
    def __init__(self, exe, snapdir, verbose=False):
        self.pe = PE(exe)
        self.verbose = verbose
        idx = json.load(open(Path(snapdir) / "index.json"))["chunks"]
        self.chunks = sorted((va, n, off) for va, n, off in idx)
        self.starts = [c[0] for c in self.chunks]
        self._rawf = open(Path(snapdir) / "rw.raw", "rb")
        self.raw = mmap.mmap(self._rawf.fileno(), 0, access=mmap.ACCESS_READ)
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.mapped = set()
        self.loads = 0
        self._map_image()
        self.fixed = []
        for base, size in ((STACK, STACK_SIZE), (SCRATCH, SCRATCH_SIZE), (TEB, 0x10000), (RET_MAGIC, PAGE)):
            self.uc.mem_map(base, size, UC_PROT_ALL)
            self.fixed.append((base, base + size))
        # minimal TEB: self pointer, stack bounds
        self.uc.mem_write(TEB + 0x30, struct.pack("<Q", TEB))
        self.uc.mem_write(TEB + 0x08, struct.pack("<QQ", STACK + STACK_SIZE, STACK))
        # TLS: gs:[0x58] -> slot array, slot 0 -> block whose static-init epoch (+0x1d48)
        # is "newer than everything", so guarded statics take their fast path.
        self.uc.mem_write(TEB + 0x58, struct.pack("<Q", TEB + 0x1000))
        self.uc.mem_write(TEB + 0x1000, struct.pack("<Q", TEB + 0x2000))
        self.uc.mem_write(TEB + 0x2000 + 0x1D48, struct.pack("<I", 0x7FFFFFFF))
        self.uc.reg_write(UC_X86_REG_GS_BASE, TEB)
        self.uc.hook_add(UC_HOOK_MEM_UNMAPPED, self._on_unmapped)
        self.slots = self._import_slots()
        self.stub_of = {va: STUBS + 16 * i for i, va in enumerate(sorted(self.slots))}
        self.thunks = {self.stub_of[va]: nm for va, nm in self.slots.items()}
        self.uc.mem_map(STUBS, 0x10000, UC_PROT_ALL)
        self.fixed.append((STUBS, STUBS + 0x10000))
        self.uc.mem_write(STUBS, b"\xc3" * 0x10000)
        self.uc.hook_add(UC_HOOK_CODE, self._on_thunk, begin=STUBS, end=STUBS + 0x10000)
        # game functions replaced by Python (allocator needs TLS heap state)
        self.fn_hooks = {0x142C92FF0: self._game_alloc}
        for a in self.fn_hooks:
            self.uc.hook_add(UC_HOOK_CODE, self._on_fn, begin=a, end=a)
        self.brk = SCRATCH
        self.trail = deque(maxlen=40)
        if verbose:
            self.uc.hook_add(UC_HOOK_BLOCK, lambda uc, a, sz, u: self.trail.append(a))

    def _snap_bytes(self, va, n):
        i = bisect.bisect_right(self.starts, va) - 1
        if i < 0:
            return None
        cva, cn, off = self.chunks[i]
        if va + n > cva + cn:
            return None
        return self.raw[off + va - cva: off + va - cva + n]

    def _map_page(self, page):
        if page in self.mapped:
            return True
        data = self._snap_bytes(page, PAGE)
        if data is None:
            o = self.pe.off(page)
            if o is None:
                return False
            data = self.pe.m[o:o + PAGE].ljust(PAGE, b"\0")
        data = bytearray(data)
        for va, stub in self.stub_of.items():
            if page <= va < page + PAGE:
                struct.pack_into("<Q", data, va - page, stub)
        self.uc.mem_map(page, PAGE, UC_PROT_ALL)
        self.uc.mem_write(page, bytes(data))
        self.mapped.add(page)
        self.loads += 1
        return True

    def _import_slots(self):
        """{iat_slot_va: name} for every by-name import."""
        pe, m = self.pe, self.pe.m
        e = struct.unpack_from("<I", m, 0x3C)[0]
        imp_rva = struct.unpack_from("<I", m, e + 24 + 112 + 8)[0]
        slots = {}
        o = pe.off(pe.base + imp_rva)
        while True:
            oft, _, _, name, ft = struct.unpack_from("<IIIII", m, o)
            if name == 0:
                break
            i = 0
            while True:
                t = struct.unpack_from("<Q", m, pe.off(pe.base + (oft or ft)) + 8 * i)[0]
                if t == 0:
                    break
                nm = ("#%d" % (t & 0xFFFF)) if t >> 63 else \
                    m[pe.off(pe.base + (t & 0x7FFFFFFF)) + 2:].split(b"\0")[0].decode()
                slots[pe.base + ft + 8 * i] = nm
                i += 1
            o += 20
        return slots

    def ensure(self, va, n):
        """Map every page of [va, va+n) (snapshot/PE data, else zero pages)."""
        p = va & ~(PAGE - 1)
        while p < va + max(n, 1):
            if any(b <= p < e for b, e in self.fixed):
                p += PAGE
                continue
            if p not in self.mapped and not self._map_page(p):
                self.uc.mem_map(p, PAGE, UC_PROT_ALL)
                self.mapped.add(p)
            p += PAGE

    def mread(self, va, n):
        self.ensure(va, n)
        return bytes(self.uc.mem_read(va, n))

    def mwrite(self, va, data):
        self.ensure(va, len(data))
        self.uc.mem_write(va, data)

    def _on_fn(self, uc, address, size, user):
        h = self.fn_hooks.get(address)
        if h:
            h()

    def _game_alloc(self):
        # FUN_142c92ff0(pool, size, ?, ?, ?, align|flags, heap)
        size = self.uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF
        sp = self.uc.reg_read(UC_X86_REG_RSP)
        align = struct.unpack("<I", self.mread(sp + 0x30, 4))[0] & 0x7FFFFFFF
        if align > 0x10000:
            align = 16
        self._ret(rax=self.alloc(max(size, 16), max(align, 16)))

    def _ret(self, rax=None, xmm0=None):
        uc = self.uc
        if rax is not None:
            uc.reg_write(UC_X86_REG_RAX, rax & 0xFFFFFFFFFFFFFFFF)
        if xmm0 is not None:
            uc.reg_write(UC_X86_REG_XMM0, xmm0)
        sp = uc.reg_read(UC_X86_REG_RSP)
        uc.reg_write(UC_X86_REG_RIP, struct.unpack("<Q", uc.mem_read(sp, 8))[0])
        uc.reg_write(UC_X86_REG_RSP, sp + 8)

    def _on_thunk(self, uc, address, size, user):
        name = self.thunks.get(address)
        if name is None:
            return
        x0, x1 = uc.reg_read(UC_X86_REG_XMM0), uc.reg_read(UC_X86_REG_XMM1)
        rcx, rdx, r8 = (uc.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8))
        if name in MATH_F:
            r = _safe(MATH_F[name])(_f32(x0))
            self._ret(xmm0=struct.unpack("<I", struct.pack("<f", r))[0])
        elif name in MATH_F2:
            r = _safe(MATH_F2[name])(_f32(x0), _f32(x1))
            self._ret(xmm0=struct.unpack("<I", struct.pack("<f", r))[0])
        elif name in MATH_D:
            r = _safe(MATH_D[name])(_f64(x0))
            self._ret(xmm0=struct.unpack("<Q", struct.pack("<d", r))[0])
        elif name in MATH_D2:
            r = _safe(MATH_D2[name])(_f64(x0), _f64(x1))
            self._ret(xmm0=struct.unpack("<Q", struct.pack("<d", r))[0])
        elif name in ("memcpy", "memmove"):
            if r8:
                self.mwrite(rcx, self.mread(rdx, r8))
            self._ret(rax=rcx)
        elif name == "memset":
            if r8:
                self.mwrite(rcx, bytes([rdx & 0xFF]) * r8)
            self._ret(rax=rcx)
        elif name == "memcmp":
            a, b = self.mread(rcx, r8), self.mread(rdx, r8)
            self._ret(rax=(a > b) - (a < b))
        elif name in ("malloc", "calloc"):
            n = rcx * (rdx if name == "calloc" else 1)
            self._ret(rax=self.alloc(max(n, 16), 16))
        elif name == "realloc":
            a = self.alloc(max(rdx, 16), 16)
            if rcx:
                self.mwrite(a, self.mread(rcx, rdx))
            self._ret(rax=a)
        elif name == "_aligned_malloc":
            self._ret(rax=self.alloc(max(rcx, 16), max(rdx, 16)))
        elif "free" in name.lower():
            self._ret(rax=0)
        elif name in ("GetTickCount64", "GetTickCount", "QueryPerformanceCounter"):
            self._ret(rax=0)
        elif name == "__stdio_common_vsprintf":
            # (options, buffer, count, format, locale, va_list)
            sp = uc.reg_read(UC_X86_REG_RSP)
            va = struct.unpack("<Q", self.mread(sp + 0x30, 8))[0]
            text = self._printf(self.cstr(uc.reg_read(UC_X86_REG_R9)), va).encode("latin1", "replace")
            if rdx and r8:
                self.mwrite(rdx, text[:r8 - 1] + b"\0")
            self._ret(rax=len(text))
        elif name == "__stdio_common_vsnprintf_s":
            # (options, buffer, size, max_count, format, locale, va_list)
            sp = uc.reg_read(UC_X86_REG_RSP)
            fmt, _, va = struct.unpack("<QQQ", self.mread(sp + 0x28, 24))
            text = self._printf(self.cstr(fmt), va).encode("latin1", "replace")
            if rdx and r8:
                self.mwrite(rdx, text[:r8 - 1] + b"\0")
            self._ret(rax=min(len(text), max(r8 - 1, 0)))
        elif name in ("strlen",):
            self._ret(rax=len(self.cstr(rcx)))
        elif name in STR_FUNCS:
            STR_FUNCS[name](self, rcx, rdx, r8)
        else:
            uc.emu_stop()
            raise RuntimeError(f"unhandled import {name}")

    def cstr(self, va, limit=0x1000):
        out = bytearray()
        while len(out) < limit:
            chunk = self.mread(va + len(out), 0x40)
            i = chunk.find(b"\0")
            if i >= 0:
                return (out + chunk[:i]).decode("latin1")
            out += chunk
        return out.decode("latin1")

    def _printf(self, fmt, va):
        """Minimal C printf over a Windows x64 va_list (8-byte slots)."""
        import re
        args = iter(range(va, va + 8 * 64, 8))

        def sub(m):
            flags, width, prec, length, conv = m.groups()
            if conv == "%":
                return "%"
            raw = struct.unpack("<Q", self.mread(next(args), 8))[0]
            if conv == "s":
                v = self.cstr(raw) if raw else "(null)"
                return ("%" + flags + width + (("." + prec) if prec else "") + "s") % v
            if conv == "c":
                return chr(raw & 0xFF)
            if conv in "fgeE":
                return ("%" + flags + width + (("." + prec) if prec else "") + conv) % _f64(raw)
            wide = length in ("ll", "I64", "z", "j", "t")
            if conv in "di":
                v = raw if wide else raw & 0xFFFFFFFF
                bits = 64 if wide else 32
                v -= (1 << bits) if v >> (bits - 1) else 0
            else:
                v = raw if wide or conv == "p" else raw & 0xFFFFFFFF
            py = {"u": "d", "i": "d", "p": "x"}.get(conv, conv)
            return ("%" + flags + width + (("." + prec) if prec else "") + py) % v

        return re.sub(r"%([-+ #0]*)(\d*)(?:\.(\d+))?(ll|l|h|hh|I64|z|j|t)?([sdiuxXcfgeEp%])", sub, fmt)

    def _map_image(self):
        # map the whole image range lazily via the hook (PE + snapshot overlay)
        pass

    def _on_unmapped(self, uc, access, address, size, value, user):
        ok = True
        for p in {address & ~(PAGE - 1), (address + max(size, 1) - 1) & ~(PAGE - 1)}:
            ok = self._map_page(p) and ok
        if not ok and self.verbose:
            rip = uc.reg_read(UC_X86_REG_RIP)
            print(f"unmapped access {address:#x} size {size} at rip {rip:#x}", file=sys.stderr)
        return ok

    def alloc(self, n, align=0x40):
        self.brk = (self.brk + align - 1) & ~(align - 1)
        a = self.brk
        self.brk += n
        self.uc.mem_write(a, b"\0" * n)
        return a

    def call(self, fn, *args, floats=None, limit=2_000_000_000):
        """Windows x64 call. `floats` maps arg position (0..3) to an f32 passed in xmmN."""
        regs = (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)
        for i, v in (floats or {}).items():
            self.uc.reg_write((UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3)[i],
                              struct.unpack("<I", struct.pack("<f", v))[0])
        sp = STACK + STACK_SIZE - 0x10000
        extra = list(args[4:])
        for i, a in enumerate(args[:4]):
            if a is not None:
                self.uc.reg_write(regs[i], a)
        # stack: return address, 0x20 shadow space, then extra args
        frame = struct.pack("<Q", RET_MAGIC) + b"\0" * 0x20 + b"".join(struct.pack("<Q", a) for a in extra)
        sp -= len(frame)
        sp &= ~0xF
        sp -= 8  # so that rsp+8 is 16-aligned at entry
        self.uc.mem_write(sp, frame)
        self.uc.reg_write(UC_X86_REG_RSP, sp)
        try:
            self.uc.emu_start(fn, RET_MAGIC, count=limit)
        except UcError as e:
            rip = self.uc.reg_read(UC_X86_REG_RIP)
            raise RuntimeError(f"emulation error {e} at rip {rip:#x}; last blocks: " + " ".join(f"{b:#x}" for b in self.trail)) from None
        return self.uc.reg_read(UC_X86_REG_RAX)

    def xmm0_f32(self):
        return _f32(self.uc.reg_read(UC_X86_REG_XMM0))

    def read(self, va, n):
        return bytes(self.uc.mem_read(va, n))


def region_count(emu, region_ua):
    """FUN_141391480 on a fresh output object (constructed by FUN_1404cfb90)."""
    mark = emu.brk
    out = emu.alloc(0x4000)
    emu.call(0x1404CFB90, out)
    pos = emu.alloc(0x10)
    emu.uc.mem_write(pos, struct.pack("<4f", 0.0, 0.0, 0.0, 1.0))
    emu.call(0x141391480, region_ua, out, pos)
    count = struct.unpack("<i", emu.read(out, 4))[0]
    emu.brk = mark  # bump allocations of this call are dead now
    return count


def ship_name(emu, seed, ship_type=0):
    """FUN_140eadaf0: the game's procedural ship name for a seed (UTF-8).

    Called by the ship-data generator FUN_1408f9650 with the ship's own seed.
    Checked: owned-ship seeds from the save give the names seen in game
    ("Areya HO7", "Ageol QG3"). Most ship types share one naming style; types 7
    and 9 use their own.
    """
    g = struct.unpack("<Q", emu.mread(0x146F6C288, 8))[0]
    mark = emu.brk
    a, b = emu.alloc(0x400), emu.alloc(0x400)
    emu.call(0x140EADAF0, g + 0xCD0, seed, a, b, ship_type)
    out = [emu.read(x, 0x100).split(b"\0")[0].decode("utf8", "replace") for x in (a, b)]
    emu.brk = mark
    return out[0] or out[1]


KEY_ATTR_FIELDS = ("trading", "wealth", "conflict", "race", "star", "tag", "anomaly",
                   "base_count", "prime_limit", None, "additional")


def key_attributes(emu, ua):
    """FUN_1413545b0(ua, out): StarSystemKeyAttributes (via FUN_141354ac0).

    Ints 0..10 as KEY_ATTR_FIELDS (index 9 holds the bytes below), bytes
    +0x24 abandoned, +0x25 pirate, +0x2c gas-giant system, +0x2d giant-only.
    Runtime inputs (game mode, discovered-settlement stats) come from the snapshot.
    """
    mark = emu.brk
    out = emu.alloc(0x80)
    emu.uc.mem_write(out, b"\0" * 0x80)
    emu.call(0x1413545B0, ua & ~(0xF << 52), out)
    raw = emu.read(out, 0x30)
    emu.brk = mark
    ints = struct.unpack_from("<11i", raw)
    d = {k: v for k, v in zip(KEY_ATTR_FIELDS, ints) if k}
    d.update(abandoned=raw[0x24], pirate=raw[0x25], giant=raw[0x2C], giant_only=raw[0x2D])
    return d


def system_bodies(emu, ua):
    """FUN_141355660(ua, out): body types (+0x640), parents (+0x600) and seeds
    (+0x400, 16 bytes each) of a system; counts at +0x690 (base) and +0x694."""
    mark = emu.brk
    out = emu.alloc(0x2000)
    emu.uc.mem_write(out, b"\0" * 0x2000)
    emu.call(0x141355660, ua & ~(0xF << 52), out)
    raw = emu.read(out, 0x700)
    emu.brk = mark
    base, extra = struct.unpack_from("<2i", raw, 0x690)
    n = base + extra
    bodies = []
    for i in range(min(n, 16)):
        seed = struct.unpack_from("<Q", raw, 0x400 + 16 * i)[0]
        bodies.append({"type": struct.unpack_from("<i", raw, 0x640 + 4 * i)[0],
                       "parent": struct.unpack_from("<i", raw, 0x600 + 4 * i)[0], "seed": seed})
    return {"base": base, "extra": extra, "bodies": bodies}


if __name__ == "__main__":
    exe, snap, cmd = sys.argv[1:4]
    if cmd in ("key-attrs", "bodies"):
        # key-attrs IN.json OUT.json : list of packed UAs (ints) -> [{ua, ...}]
        import time
        emu = Emu(exe, snap)
        fn = key_attributes if cmd == "key-attrs" else system_bodies
        rows, t = [], time.time()
        for ua in json.load(open(sys.argv[4])):
            try:
                rows.append({"ua": ua, **fn(emu, ua)})
            except RuntimeError as e:
                rows.append({"ua": ua, "error": str(e)[:200]})
        json.dump(rows, open(sys.argv[5], "w"))
        print(f"{len(rows)} systems in {time.time() - t:.0f}s", file=sys.stderr)
        sys.exit()
    emu = Emu(exe, snap, verbose=True)
    if cmd == "region-batch":
        # region-batch IN.json OUT.json : [{"galaxy","region":[x,y,z],...}] -> adds "count"
        import time
        rows = json.load(open(sys.argv[4]))
        t = time.time()
        for r in rows:
            x, y, z = r["region"]
            ua = (x & 0xFFF) | (z & 0xFFF) << 12 | (y & 0xFF) << 24 | (r.get("galaxy", 0) & 0xFF) << 32
            try:
                r["count"] = region_count(emu, ua)
            except RuntimeError as e:
                r["error"] = str(e)[:200]
        json.dump(rows, open(sys.argv[5], "w"))
        print(f"{len(rows)} regions in {time.time() - t:.0f}s", file=sys.stderr)
    if cmd == "ship-name":
        # ship-name SEED [TYPE] ...  e.g. ship-name 0xF69A262062476CDC
        for a in sys.argv[4:]:
            seed, _, typ = a.partition(":")
            print(f"{int(seed, 16):#018x} {ship_name(emu, int(seed, 16), int(typ or 0))!r}")
    if cmd == "region-count":
        for a in sys.argv[4:]:
            ua = int(a, 16) & ~(0xFFF << 40) & ~(0xF << 52)  # system 0, planet 0
            print(f"{ua:#014x} count {region_count(emu, ua)} (pages loaded {emu.loads})")
