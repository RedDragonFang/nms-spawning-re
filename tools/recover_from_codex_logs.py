#!/usr/bin/env python3
"""Reconstruct files of the lost nms-spawn-predictor repo from Codex session logs.

Replays, in timestamp order and per file:
  * apply_patch "Add File"            -> full content
  * apply_patch "Update File" hunks   -> applied to known content (fails -> unknown)
  * exec_command reads (cat / sed -n 'A,Bp' / nl -ba | sed -n) -> full or partial snapshots

Usage: recover_from_codex_logs.py OUT_DIR SESSION.jsonl [SESSION.jsonl ...]
Writes OUT_DIR/<repo-relative path> plus OUT_DIR/_report.json.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOTS = [
    "/var/home/admin/Documents/nms-spawn-predictor/",
    "/home/admin/Documents/nms-spawn-predictor/",
    "/var/home/admin/Documents/nms/",
    "/home/admin/Documents/nms/",
]
# Codex's sandboxed shell printed these before many outputs.
NOISE_RE = re.compile(r"^(error: Loading sysroot: Connecting to system bus|\(process:\d+\): dconf-CRITICAL \*\*)")
TRUNC_MARKERS = ("Warning: truncated output", "Total output lines:", "tokens truncated", "…truncated", "[... output truncated")


def norm(path: str, workdir: str | None) -> str | None:
    if not path.startswith("/"):
        if not workdir:
            return None
        path = workdir.rstrip("/") + "/" + path
    path = re.sub(r"/\./", "/", path)
    for i, r in enumerate(ROOTS):
        if path.startswith(r):
            prefix = "nms-spawn-predictor/" if i < 2 else "nms/"
            return prefix + path[len(r):]
    return None


@dataclass
class FileState:
    text: list[str] | None = None          # known full content (lines, no newline)
    source: str = ""
    partial: dict[int, str] = field(default_factory=dict)  # line_no -> text since last edit
    eof: int | None = None
    events: list[str] = field(default_factory=list)
    failed_hunks: int = 0
    applied_hunks: int = 0
    last_good: str = ""
    degraded: bool = False
    healed: int = 0


def parse_patch(body: str):
    """Yield (op, path, payload) from a Codex apply_patch body."""
    lines = body.split("\n")
    i = 0
    while i < len(lines):
        m = re.match(r"\*\*\* (Add|Update|Delete) File: (.+)$", lines[i])
        if not m:
            i += 1
            continue
        op, path = m.group(1), m.group(2).strip()
        i += 1
        chunk = []
        while i < len(lines) and not re.match(r"\*\*\* (Add|Update|Delete) File: |\*\*\* End Patch", lines[i]):
            chunk.append(lines[i])
            i += 1
        yield op, path, chunk


def split_hunks(chunk: list[str]):
    hunks, cur, anchor = [], None, None
    move_to = None
    for ln in chunk:
        if ln.startswith("*** Move to: "):
            move_to = ln[len("*** Move to: "):].strip()
            continue
        if ln.startswith("@@"):
            if cur:
                hunks.append((anchor, cur))
            anchor = ln[2:].strip() or None
            cur = []
            continue
        if ln.startswith("*** End of File"):
            continue
        if cur is None:
            cur = []
        if ln[:1] in (" ", "-", "+"):
            cur.append(ln)
        elif ln == "":
            cur.append(" ")
    if cur:
        hunks.append((anchor, cur))
    return hunks, move_to


def apply_hunk(text: list[str], anchor, hunk) -> list[str] | None:
    old = [l[1:] for l in hunk if l[0] in " -"]
    new = [l[1:] for l in hunk if l[0] in " +"]
    start = 0
    if anchor:
        for idx, t in enumerate(text):
            if t.strip() == anchor.strip():
                start = idx
                break
    if not old:  # pure insertion at anchor end / file end
        pos = start + 1 if anchor else len(text)
        return text[:pos] + new + text[pos:]
    for strip in (lambda s: s, lambda s: s.rstrip(), lambda s: s.strip()):
        o = [strip(x) for x in old]
        for base in (start, 0):
            for idx in range(base, len(text) - len(old) + 1):
                if [strip(x) for x in text[idx: idx + len(old)]] == o:
                    return text[:idx] + new + text[idx + len(old):]
    return None


READ_RE = [
    # nl -ba FILE | sed -n 'A,Bp'
    (re.compile(r"^nl -ba (\S+|'[^']+'|\"[^\"]+\")\s*\|\s*sed -n '(\d+),(\d+)p'$"), "nl"),
    (re.compile(r"^sed -n '(\d+),(\d+)p' (\S+|'[^']+'|\"[^\"]+\")$"), "sed"),
    (re.compile(r"^cat (\S+|'[^']+'|\"[^\"]+\")$"), "cat"),
]


def parse_read(cmd: str):
    cmd = cmd.strip()
    m = re.match(r"^cd (\S+) && (.+)$", cmd)
    cd = None
    if m:
        cd, cmd = m.group(1), m.group(2)
    for rx, kind in READ_RE:
        mm = rx.match(cmd)
        if not mm:
            continue
        if kind == "nl":
            f, a, b = mm.group(1), int(mm.group(2)), int(mm.group(3))
        elif kind == "sed":
            a, b, f = int(mm.group(1)), int(mm.group(2)), mm.group(3)
        else:
            f, a, b = mm.group(1), 1, None
        return kind, shlex.split(f)[0], a, b, cd
    return None


def output_body(out: str) -> str | None:
    if any(t in out for t in TRUNC_MARKERS):
        return None
    m = re.search(r"\nOutput:\n", out)
    if not m:
        return None
    head = out[: m.start()]
    if re.search(r"exit(ed with)? code (?!0\b)\d+", head, re.I):
        return None
    body = out[m.end():]
    lines = body.split("\n")
    while lines:
        if NOISE_RE.match(lines[0]):
            lines.pop(0)
        elif lines[0] == "" and len(lines) > 1 and NOISE_RE.match(lines[1]):
            lines.pop(0)
        else:
            break
    return "\n".join(lines)


def heal(text: list[str], parsed, at_eof: bool = False) -> bool:
    """Overwrite the region of `text` matching a later authoritative range read."""
    chunk = [t for _, t in parsed]
    a = parsed[0][0]
    if text[a - 1: a - 1 + len(chunk)] == chunk:
        return False
    def find(line, near):
        if len(line.strip()) < 8:
            return None
        hits = [i for i, t in enumerate(text) if t == line]
        return min(hits, key=lambda i: abs(i - near)) if hits else None
    head = next(((j, i) for j, ln in enumerate(chunk[:15]) if (i := find(ln, a - 1 + j)) is not None), None)
    tail = next(((j, i) for j in range(len(chunk) - 1, max(-1, len(chunk) - 16), -1) if (i := find(chunk[j], a - 1 + j)) is not None), None)
    if head and at_eof:
        # The read ran past end-of-file, so everything after its start is known.
        s0 = head[1] - head[0]
        if s0 < 0:
            return False
        text[s0:] = chunk
        return True
    if not head or not tail:
        return False
    s0 = head[1] - head[0]
    e0 = tail[1] + (len(chunk) - tail[0])
    if s0 < 0 or e0 <= s0 or abs((e0 - s0) - len(chunk)) > 400:
        return False
    text[s0:e0] = chunk
    return True


def main() -> None:
    out_dir = Path(sys.argv[1])
    events = []
    for sess in sys.argv[2:]:
        calls = {}
        for line in open(sess, encoding="utf-8"):
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                continue
            p = o.get("payload") or {}
            ts = o.get("timestamp", "")
            t = p.get("type")
            if t == "custom_tool_call" and p.get("name") == "apply_patch":
                calls[p["call_id"]] = ("patch", ts, p.get("input", ""), None)
            elif t == "function_call" and p.get("name") == "exec_command":
                try:
                    a = json.loads(p.get("arguments", "{}"))
                except json.JSONDecodeError:
                    continue
                calls[p["call_id"]] = ("exec", ts, a.get("cmd", ""), a.get("workdir"))
            elif t in ("custom_tool_call_output", "function_call_output"):
                c = calls.pop(p.get("call_id"), None)
                if not c:
                    continue
                out = p.get("output", "")
                if isinstance(out, dict):
                    out = out.get("content", "") or json.dumps(out)
                if c[0] == "patch":
                    if "Success" in out or "Updated the following" in out:
                        events.append((c[1], "patch", c[2], None, Path(sess).name))
                else:
                    events.append((c[1], "exec", c[2], (c[3], out), Path(sess).name))
    events.sort(key=lambda e: e[0])
    cutoff = os.environ.get("RECOVER_UNTIL")  # ISO timestamp; replay only earlier events
    if cutoff:
        events = [e for e in events if e[0] < cutoff]

    files: dict[str, FileState] = {}

    def handle_read(k, f, a, b, cd, workdir, lines, ts):
        rel = norm(f, cd or workdir)
        if not rel:
            return
        if k == "nl":
            parsed = []
            for ln in lines:
                mm = re.match(r"^\s*(\d+)\t?(.*)$", ln)
                if not mm:
                    parsed = None
                    break
                parsed.append((int(mm.group(1)), mm.group(2)))
            if parsed is None:
                return
        else:
            parsed = [(a + i, ln) for i, ln in enumerate(lines)]
        s = st(rel)
        if k == "cat":
            if not parsed:
                return
            s.text, s.source, s.last_good = [t for _, t in parsed], f"cat@{ts}", ts
            s.partial.clear(); s.eof = None
            s.events.append(f"{ts} full read")
            return
        for n, t in parsed:
            s.partial[n] = t
        hit_eof = b is not None and len(parsed) < (b - a + 1)
        if s.text is not None and parsed:
            if heal(s.text, parsed, at_eof=hit_eof):
                s.healed += 1
        if hit_eof:
            s.eof = (parsed[-1][0] if parsed else a - 1)
        if s.eof is not None and all(i in s.partial for i in range(1, s.eof + 1)):
            full = [s.partial[i] for i in range(1, s.eof + 1)]
            if s.text is not None and s.text != full:
                s.events.append(f"{ts} partial reads disagree with replayed text; trusting reads")
            s.text, s.source, s.last_good = full, f"reads@{ts}", ts
            s.events.append(f"{ts} assembled from range reads")



    def st(rel):
        return files.setdefault(rel, FileState())

    for ts, kind, payload, extra, sess in events:
        if kind == "patch":
            for op, path, chunk in parse_patch(payload):
                rel = norm(path, None)
                if not rel:
                    continue
                s = st(rel)
                if op == "Add":
                    s.text = [l[1:] if l.startswith("+") else l for l in chunk]
                    if s.text and s.text[-1] == "":
                        s.text.pop()
                    s.source, s.last_good = f"add@{ts}", ts
                    s.partial.clear(); s.eof = None
                    s.events.append(f"{ts} add")
                elif op == "Delete":
                    s.text = None; s.source = f"deleted@{ts}"
                    s.events.append(f"{ts} delete")
                else:
                    hunks, move_to = split_hunks(chunk)
                    s.partial.clear(); s.eof = None
                    if s.text is None:
                        s.failed_hunks += len(hunks)
                        s.events.append(f"{ts} update (no base, {len(hunks)} hunks lost)")
                    else:
                        for anchor, h in hunks:
                            r = apply_hunk(s.text, anchor, h)
                            if r is None:
                                s.failed_hunks += 1
                                s.degraded = True
                                s.events.append(f"{ts} hunk FAILED (kept stale text)")
                                continue
                            s.text = r
                            s.applied_hunks += 1
                        s.last_good = ts
                        s.events.append(f"{ts} update ({len(hunks)} hunks)")
                    if move_to:
                        nrel = norm(move_to, None)
                        if nrel:
                            files[nrel] = files.pop(rel)
        else:
            workdir, out = extra
            body = output_body(out)
            if body is None:
                continue
            all_lines = body.split("\n")
            if all_lines and all_lines[-1] == "":
                all_lines.pop()
            parts = [x.strip() for x in re.split(r"\s*(?:&&|;)\s*", payload.strip())]
            cd0 = None
            if parts and parts[0].startswith("cd "):
                cd0 = parts.pop(0)[3:].strip()
            reads = [parse_read(x) for x in parts]
            if not reads or any(r is None for r in reads):
                if len(parts) == 1 and parse_read(payload):
                    reads = [parse_read(payload)]
                else:
                    continue
            if len(reads) > 1 and any(r[0] == "cat" or r[3] is None for r in reads[:-1]):
                continue
            pos = 0
            for idx, r in enumerate(reads):
                k, f, a, b, cd = r
                if idx < len(reads) - 1:
                    need = b - a + 1
                    rel_i = norm(f, cd or cd0 or workdir)
                    known = files.get(rel_i) if rel_i else None
                    if known is None or known.text is None or known.degraded:
                        break  # can't tell where this file's output ends; drop the rest
                    need = max(0, min(need, len(known.text) - a + 1))
                    lines = all_lines[pos: pos + need]; pos += need
                else:
                    lines = all_lines[pos:]
                handle_read(k, f, a, b, cd or cd0, workdir, lines, ts)

    report = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    for rel, s in sorted(files.items()):
        status = ("approx" if s.degraded else "complete") if s.text is not None else ("partial" if s.partial else "lost")
        dest = out_dir / rel
        if s.text is not None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text("\n".join(s.text) + "\n", encoding="utf-8")
        elif s.partial:
            dest = dest.with_name(dest.name + ".PARTIAL.txt")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text("\n".join(f"{n:6d}| {t}" for n, t in sorted(s.partial.items())) + "\n", encoding="utf-8")
        report[rel] = {
            "status": status,
            "lines": len(s.text) if s.text else len(s.partial),
            "source": s.source,
            "last_good": s.last_good,
            "applied_hunks": s.applied_hunks,
            "lost_hunks": s.failed_hunks,
            "healed_reads": s.healed,
            "last_event": s.events[-1] if s.events else "",
        }
    (out_dir / "_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    c = {}
    for v in report.values():
        c[v["status"]] = c.get(v["status"], 0) + 1
    print(json.dumps(c))


if __name__ == "__main__":
    main()
