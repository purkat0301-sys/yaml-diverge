"""Check the two resolvers against real parsers, one plain scalar at a time.

    python eval/resolver_eval.py [N] [SEED]

Judges: PyYAML (YAML 1.1) and ruamel.yaml in version-1.1 and version-1.2
mode. Needs PyYAML and ruamel.yaml installed (eval-only dependencies).
"""
from __future__ import annotations

import datetime
import io
import json
import math
import os
import subprocess
import random
import sys

import yaml
from ruamel.yaml import YAML

from yaml_diverge.core import Reading, resolve11, resolve12

ALPHA = list("0123456789") * 3 + list("_:.+-eExXobB") + list("ynYNofOFtTrul~") + ["yes", "no", "on", "off", "true", "false", "null", "inf", "nan", ".inf", ".nan", "0x", "0b", "0o", "00", "1e", "e+", "e-"]
HAND = ("yes Yes YES no No NO y n Y N true True TRUE tRue false False FALSE on On ON oN off Off OFF "
        "null Null NULL ~ nUll 0 -0 +0 00 007 0777 0o17 0O17 0x1F 0X1f 0b101 0B101 1_000 1__0 _1 1_ 0_ 0__ 1:30 "
        "1:60 1:5 12:30:45 -1:30 +1:30 0:30 01:30 1:30.5 190:20:30.15 1e3 1E3 1e+3 1e-3 1.0e3 1.0e+3 1.0E-3 "
        ".5 5. 5.0 .inf -.inf +.inf .Inf .INF .nan .NaN .NAN inf nan Inf NaN 1.5 -1.5 +1.5 1.2.3 1.10 "
        "2001-12-14 2001-1-1 2001-12-14t21:59:43.10-05:00 2001-12-14T21:59:43Z 2001-12-14 21:59:43 -0 -1 +1 "
        "9223372036854775808 0e0 0.0e+0 1_0.5 .5_5 abc 0x 0b 0o 0xG 08 09 0.").split()


SPACED = ["2001-12-14 21:59:43.10 -5", "2001-12-14 21:59:43.10 +05:30", "2001-12-14  21:59:43 Z", "2001-12-14 21:59:43",
          "2001-12-14T21:59:43 Z", "2001-12-14 1:02:03", "2001-12-14 21:59", "2001-12-14 21:59:43.10-5", "2001-12-14 x"]


def gen(rng: random.Random) -> str:
    return "".join(rng.choice(ALPHA) for _ in range(rng.randint(1, 6)))


def pyl_to_reading(v) -> Reading:
    if v is None:
        return Reading("null", None)
    if isinstance(v, bool):
        return Reading("bool", v)
    if isinstance(v, int):
        return Reading("int", int(v))
    if isinstance(v, float):
        return Reading("float", float(v))
    if isinstance(v, str):
        return Reading("str", str(v))
    if isinstance(v, (datetime.date, datetime.datetime)):
        return Reading("timestamp", "")
    return Reading("other", repr(v))


def ok_plain(s: str) -> bool:
    if not s or s != s.strip() or ": " in s or " #" in s or s.endswith(":"):
        return False
    if s.startswith(("---", "...", "<<")) or s[0] in "-?:" and not (s[0] in "+-" and s[1:2].isdigit()) and s[:2] not in ("-.",):
        return False
    return not s.startswith("-.") or s[2:3].isdigit() or s[2:] in ("inf", "Inf", "INF")


def load_all(loader, items):
    doc = "".join(f"- {s}\n" for s in items)
    try:
        return loader(doc)
    except Exception:
        res = []
        for s in items:
            try:
                res.append(loader(f"- {s}\n")[0])
            except Exception:
                res.append(Exception)
        return res


JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "js_judge.js")


def js_judge(version, items):
    env = dict(os.environ, NODE_PATH=os.environ.get("NODE_PATH", "/workspace/forge/evaljs/node_modules"))
    p = subprocess.run(["node", JS], input=json.dumps({"version": version, "items": items}),
                       capture_output=True, text=True, env=env, check=True)
    out = []
    for r in json.loads(p.stdout):
        if r["t"] == "error":
            out.append(Exception)
        elif r["t"] == "int":
            out.append(Reading("int", int(r["v"])))
        elif r["t"] == "float":
            out.append(Reading("float", math.nan if r["v"] == "nan" else float(r["v"])))
        elif r["t"] == "null":
            out.append(Reading("null", None))
        elif r["t"] == "timestamp":
            out.append(Reading("timestamp", ""))
        else:
            out.append(Reading(r["t"], r.get("v")))
    return out


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 20261129
    rng = random.Random(seed)
    items = list(HAND) + SPACED
    seen = set(items)
    while len(items) < n:
        s = gen(rng)
        if s not in seen:
            seen.add(s)
            items.append(s)
    items = [s for s in items if ok_plain(s)]

    def py11(doc):
        return yaml.load(doc, Loader=yaml.SafeLoader)

    def rz(ver):
        def f(doc):
            y = YAML(typ="safe")
            y.version = ver
            return y.load(io.StringIO(doc))
        return f

    def run_py(loader):
        return [x if x is Exception else pyl_to_reading(x) for x in
                (r if r is Exception else r for r in load_all(loader, items))]

    judges = [
        ("PyYAML (1.1)", run_py(py11), lambda s: resolve11(s), True),
        ("JS yaml, version 1.1", js_judge("1.1", items), lambda s: resolve11(s, wide=True), True),
        ("JS yaml, version 1.2 (core schema)", js_judge("1.2", items), resolve12, True),
        ("ruamel.yaml, version 1.2", run_py(rz((1, 2))), resolve12, False),
    ]
    print(f"{len(items)} plain scalars ({len(HAND)} hand-picked, rest random, seed {seed})")
    detail = []
    for name, got, mine, strict in judges:
        agree = skipped = 0
        diffs = []
        for s, g in zip(items, got):
            if g is Exception:
                skipped += 1
                continue
            m = mine(s)
            if m.same(g) or (m.type == "timestamp" and g.type == "timestamp"):
                agree += 1
            else:
                diffs.append((s, m.show(), g.show()))
        tag = "agree with" if strict else "agree with (lenient judge, see docs/EVAL.md)"
        print(f"{agree:6d} / {agree + len(diffs):<6d} {tag} {name}   (judge rejected {skipped} strings)")
        detail.append((name, strict, diffs))
    for name, strict, diffs in detail:
        nan = [d for d in diffs if d[2] == "float nan" and d[1].startswith("str")]
        if nan:
            print(f"  {len(nan)} of the {len(diffs)} differences vs {name} are strings such as 'e9' or '.' that "
                  f"the judge reads as NaN; not counted below")
            diffs = [d for d in diffs if d not in nan]
        for s, a, b in diffs[:12]:
            print(f"  DIFF vs {name}: {s!r}: mine {a} / judge {b}")
        if len(diffs) > 12:
            print(f"  ... {len(diffs) - 12} more vs {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
