#!/usr/bin/env python3
"""Check an OKF v0.2 bundle for conformance (SPEC §11) plus project conventions.

Usage: okf_check.py [BUNDLE_DIR]   (default: okf/ next to this repo's tools/)
Exit 1 on any error. Warnings don't fail.
"""
from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

RESERVED = {"index.md", "log.md"}
ACTOR = re.compile(r"^(human:|process:)\S+$|^[^/\s]+/\S+$")


def frontmatter(text: str):
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("unterminated frontmatter")
    return yaml.safe_load(text[4:end]) or {}, text[end + 5:]


def check_ts(v, where, errors):
    if isinstance(v, datetime):
        if v.tzinfo is None:
            errors.append(f"{where}: timestamp lacks UTC offset")
    elif not (isinstance(v, str) and re.match(r"^\d{4}-\d\d-\d\dT.*([+-]\d\d:\d\d|Z)$", v)):
        errors.append(f"{where}: not an ISO 8601 datetime with offset: {v!r}")


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "okf"
    errors, warnings, n = [], [], 0
    for p in sorted(root.rglob("*.md")):
        rel = p.relative_to(root).as_posix()
        text = p.read_text(encoding="utf-8")
        try:
            fm, body = frontmatter(text)
        except (ValueError, yaml.YAMLError) as e:
            errors.append(f"{rel}: bad frontmatter: {e}")
            continue
        if p.name in RESERVED:
            if fm and not (rel == "index.md" and set(fm) <= {"okf_version"}):
                errors.append(f"{rel}: reserved file may not carry frontmatter")
            if p.name == "log.md":
                for h in re.findall(r"^## (.+)$", body, re.M):
                    if not re.match(r"^\d{4}-\d\d-\d\d$", h):
                        errors.append(f"{rel}: log heading not YYYY-MM-DD: {h}")
            continue
        n += 1
        if not isinstance(fm, dict) or not str(fm.get("type", "")).strip():
            errors.append(f"{rel}: missing non-empty `type`")
            continue
        for k in ("title", "description"):
            if k not in fm:
                warnings.append(f"{rel}: missing recommended `{k}`")
        if fm.get("status", "stable") not in ("draft", "stable", "deprecated"):
            errors.append(f"{rel}: status must be draft|stable|deprecated")
        gen = fm.get("generated")
        if gen is not None:
            if not isinstance(gen, dict) or not gen.get("by"):
                errors.append(f"{rel}: generated.by required")
            else:
                if not ACTOR.match(str(gen["by"])):
                    errors.append(f"{rel}: bad actor {gen['by']!r}")
                if "at" in gen:
                    check_ts(gen["at"], f"{rel}: generated.at", errors)
        ver = fm.get("verified")
        for i, v in enumerate([ver] if isinstance(ver, dict) else (ver or [])):
            if not ACTOR.match(str(v.get("by", ""))):
                errors.append(f"{rel}: verified[{i}].by bad actor")
            if "at" in v:
                check_ts(v["at"], f"{rel}: verified[{i}].at", errors)
        ids = set()
        for i, s in enumerate(fm.get("sources") or []):
            if not s.get("resource"):
                errors.append(f"{rel}: sources[{i}].resource required")
            if s.get("id"):
                ids.add(str(s["id"]))
        for fn in set(re.findall(r"\[\^([^\]]+)\]", body)):
            if fn not in ids:
                warnings.append(f"{rel}: footnote [^{fn}] has no matching sources[].id")
        if "recovered-5.97" in (fm.get("tags") or []) and fm.get("status") != "draft" and not ver:
            errors.append(f"{rel}: recovered-5.97 concept must stay draft until verified")
        for link in re.findall(r"\]\((/[^)#]+\.md)", body):
            if not (root / link.lstrip("/")).exists():
                warnings.append(f"{rel}: broken bundle link {link}")
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print(f"{'FAIL' if errors else 'PASS'}: {n} concepts, {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
