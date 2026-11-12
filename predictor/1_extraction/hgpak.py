#!/usr/bin/env python3
"""
HGPAK reader for No Man's Sky 5.x .pak archives.

NMS dropped Sony PSARC for a custom "HGPAK" container (zstd, block-compressed).
Format (little-endian), reverse-engineered in Phase 1 — see docs/algorithm_notes.md:

  Header 0x30 bytes: magic "HGPAK\0\0\0", u64 version, u64 num_files,
                     u64 num_blocks, u64 flag, u64 data_start
  Entry table @0x30: num_files * {char[16] name_md5, u64 offset, u64 size}
                     stream position = offset - data_start (entry 0 = manifest)
  Block table:       num_blocks * u64  (compressed size of each block)
  Data @data_start:  num_blocks zstd frames, 16-byte aligned, each -> 0x10000 B

Virtual stream begins with a \r\n-separated lowercase path manifest.

Pure stdlib (Python 3.14 `compression.zstd`).
"""

import struct
import hashlib
from pathlib import Path
from compression import zstd as _zstd

BLOCK_DECOMP = 0x10000


class HGPAK:
    def __init__(self, path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self._parse()

    def _parse(self):
        d = self.data
        if d[:5] != b"HGPAK":
            raise ValueError(f"{self.path.name}: not HGPAK (magic={d[:5]!r})")
        (self.version, self.num_files, self.num_blocks,
         self.flag, self.data_start) = struct.unpack_from("<5Q", d, 8)

        # Entry table
        self.entries = []
        for i in range(self.num_files):
            base = 0x30 + i * 32
            name_md5 = d[base:base + 16]
            offset, size = struct.unpack_from("<QQ", d, base + 16)
            self.entries.append({"md5": name_md5, "offset": offset, "size": size})

        # Block compressed-size table
        btab = 0x30 + self.num_files * 32
        self.block_sizes = list(struct.unpack_from(f"<{self.num_blocks}Q", d, btab))

        self._stream = None
        self._names_built = False

    @property
    def stream(self):
        """Lazily decompress the full virtual stream."""
        if self._stream is None:
            self._stream = self._decompress_upto(None)
        return self._stream

    def _decompress_upto(self, min_bytes):
        """Decompress blocks until at least min_bytes are available (None=all)."""
        out = bytearray()
        pos = self.data_start
        for csize in self.block_sizes:
            out += _zstd.decompress(self.data[pos:pos + csize])
            pos = (pos + csize + 15) & ~15
            if min_bytes is not None and len(out) >= min_bytes:
                break
        return bytes(out)

    # Path manifest bytes are restricted to this charset; the contiguous run of
    # these bytes at the start of the stream is the full \r\n-separated manifest.
    _MANIFEST_BYTES = frozenset(
        b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/._- \r\n")

    def _manifest_end(self, head):
        """Byte length of the contiguous path-text manifest at the start of head.

        The old reader assumed min(offset) was the manifest length; that holds
        only when file offsets are stream-absolute. Large paks (e.g. Precache)
        store data-relative offsets smaller than the manifest, so that estimate
        truncated the manifest and corrupted the md5->path mapping. Scanning the
        path charset finds the true end regardless of offset semantics.
        """
        n = len(head)
        end = 0
        mb = self._MANIFEST_BYTES
        while end < n and head[end] in mb:
            end += 1
        return end

    def manifest_names(self):
        """Read just the path manifest (decompresses only enough blocks)."""
        # Decompress generously; the manifest can be ~1MB on large paks.
        guess = max(e["offset"] for e in self.entries) if self.entries else 0
        head = self._stream if self._stream is not None else self._decompress_upto(
            min(len(self.data), guess) + 0x100000)
        end = self._manifest_end(head)
        manifest = head[:end].decode("latin1")
        return [ln.strip().lstrip("/")
                for ln in manifest.replace("\r\n", "\n").split("\n") if ln.strip()]

    def _build_names(self):
        if self._names_built:
            return
        stream = self.stream
        end = self._manifest_end(stream)
        self.manifest_end = end
        manifest = stream[:end].decode("latin1")
        self.file_list = [ln.strip().lstrip("/")
                          for ln in manifest.replace("\r\n", "\n").split("\n")
                          if ln.strip()]
        # Entry offsets are archive-file positions in a virtual space where the
        # decompressed stream starts at data_start (the manifest's own entry has
        # offset == data_start in every v2 pak). Earlier heuristics (stream-
        # absolute, or aligned manifest end) read the wrong bytes; see okf
        # finding hgpak-offset-base-bug.
        self.data_base = -self.data_start
        # Map by MD5 of the path (authoritative); fall back to offset order.
        md5_to_name = {hashlib.md5(p.encode("utf-8")).digest(): p
                       for p in self.file_list}
        self.name_to_entry = {}
        unmatched = []
        for e in self.entries:
            name = md5_to_name.get(e["md5"])
            if name:
                self.name_to_entry[name] = e
            else:
                unmatched.append(e)
        if unmatched:
            # Fallback: assign remaining names by offset order.
            used = set(self.name_to_entry)
            rem_names = [n for n in self.file_list if n not in used]
            rem_entries = sorted(unmatched, key=lambda e: e["offset"])
            for n, e in zip(rem_names, rem_entries):
                self.name_to_entry[n] = e
        self._names_built = True

    def list_files(self):
        self._build_names()
        return list(self.file_list)

    def read(self, name):
        self._build_names()
        e = self.name_to_entry[name]
        start = self.data_base + e["offset"]
        return self.stream[start:start + e["size"]]

    def find_basename(self, basename):
        """Return list of full paths whose basename matches (case-insensitive)."""
        self._build_names()
        t = basename.upper()
        return [p for p in self.file_list if p.upper().rsplit("/", 1)[-1] == t]


if __name__ == "__main__":
    import sys
    h = HGPAK(sys.argv[1])
    print(f"{h.path.name}: HGPAK v{h.version} files={h.num_files} "
          f"blocks={h.num_blocks} stream={len(h.stream):#x}")
    files = h.list_files()
    print(f"manifest names: {len(files)}")
    for f in files[:20]:
        print("  ", f)
