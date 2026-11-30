from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .core import YamlError, fix, scan


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _line(path: str, f) -> str:
    return (f"{path}:{f.line}:{f.column}: {f.text!r} ({f.role}) - {f.kind}\n"
            f"    YAML 1.1 reads {f.yaml11.show()}, YAML 1.2 reads {f.yaml12.show()}")


def _scan(args) -> int:
    total = files = 0
    bad = False
    out = []
    for path in args.files:
        try:
            found = scan(_read(path), wide=args.wide, merge_keys=args.merge_keys)
        except (YamlError, OSError, UnicodeDecodeError) as exc:
            print(f"{path}: cannot read: {exc}", file=sys.stderr)
            bad = True
            continue
        if found:
            files += 1
        total += len(found)
        if args.format == "json":
            out += [{"file": path, "line": f.line, "column": f.column, "text": f.text, "role": f.role,
                     "kind": f.kind, "yaml11": f.yaml11.show(), "yaml12": f.yaml12.show()} for f in found]
        else:
            for f in found:
                print(_line(path, f))
    if args.format == "json":
        print(json.dumps(out, indent=2))
    elif not bad:
        print(f"{total} scalar(s) read differently in {files} of {len(args.files)} file(s)" if total
              else f"no differences found in {len(args.files)} file(s)")
    if bad:
        return 2
    return 1 if total else 0


def _fix(args) -> int:
    try:
        src = _read(args.file)
        new, n = fix(src, wide=args.wide)
    except (YamlError, OSError, UnicodeDecodeError) as exc:
        print(f"{args.file}: cannot read: {exc}", file=sys.stderr)
        return 2
    if args.in_place:
        if args.file == "-":
            print("--in-place needs a file name", file=sys.stderr)
            return 2
        if n:
            with open(args.file, "w", encoding="utf-8", newline="") as fh:
                fh.write(new)
        print(f"{args.file}: quoted {n} scalar(s)", file=sys.stderr)
    else:
        sys.stdout.write(new)
        print(f"quoted {n} scalar(s)", file=sys.stderr)
    left = len(scan(new, wide=args.wide))
    if left:
        print(f"{left} scalar(s) are still reported (multi-line plain scalars are not rewritten)", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="yaml-diverge", description="Find YAML values that YAML 1.1 and YAML 1.2 read differently.")
    p.add_argument("--version", action="version", version=f"yaml-diverge {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="list plain scalars that differ between YAML 1.1 and 1.2 (exit 1 if any)")
    s.add_argument("files", nargs="+", help="YAML files, or - for stdin")
    s.add_argument("--wide", action="store_true", help="also report what looser 1.1 parsers do: y/n, 1e3, 09:30, 2001-1-1")
    s.add_argument("--merge-keys", action="store_true",
                   help="also report << merge keys: YAML 1.1 merges the mapping in, YAML 1.2 keeps a key named <<")
    s.add_argument("--format", choices=("text", "json"), default="text")
    s.set_defaults(fn=_scan)
    f = sub.add_parser("fix", help="double-quote every single-line scalar that scan reports")
    f.add_argument("file", help="a YAML file, or - for stdin")
    f.add_argument("--wide", action="store_true")
    f.add_argument("--in-place", action="store_true", help="rewrite the file instead of printing")
    f.set_defaults(fn=_fix)
    args = p.parse_args(argv)
    return args.fn(args)
