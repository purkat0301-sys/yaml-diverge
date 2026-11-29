"""Generate random config-like YAML documents and check scan() and fix() on them.

    python eval/synth_eval.py [N] [SEED]

Judges are the same real parsers as in suite_eval.py. Documents are built
from a pool of risky and ordinary scalars (the generator is mine, so this
shows the scanner agrees with the parsers on this mix, not how common any
risky value is in real files).
"""
from __future__ import annotations

import os
import random
import sys

import yaml

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from resolver_eval import ALPHA, HAND, SPACED, ok_plain  # noqa: E402
from suite_eval import PairLoader, canon, js, norm_py  # noqa: E402

from yaml_diverge.core import fix, resolve11, scan  # noqa: E402

SAFE = ["hello", "app", "v1.2", "name", "http://x.example/a", "a-b", "1.5", "42", "true", "null", "~", "main", "3.10", "x y", "-5"]


def pick(rng, pool):
    while True:
        if rng.random() < 0.5:
            s = rng.choice(pool)
        else:
            s = "".join(rng.choice(ALPHA) for _ in range(rng.randint(1, 5)))
        if ok_plain(s) and "," not in s:
            return s


def render(rng, pool, depth, ind):
    lines = []
    keys = set()
    for _ in range(rng.randint(1, 4)):
        k = pick(rng, pool)
        if k in keys:
            continue
        keys.add(k)
        r = rng.random()
        if depth < 2 and r < 0.25:
            lines.append(f"{ind}{k}:")
            lines += render(rng, pool, depth + 1, ind + "  ")
        elif r < 0.5:
            lines.append(f"{ind}{k}:")
            lines += [f"{ind}  - {pick(rng, pool)}" for _ in range(rng.randint(1, 3))]
        elif r < 0.65:
            lines.append(f"{ind}{k}: [" + ", ".join(pick(rng, pool) for _ in range(rng.randint(1, 3))) + "]")
        else:
            lines.append(f"{ind}{k}: {pick(rng, pool)}")
    return lines


def js_scalars(items):
    import json, os, subprocess
    here = os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ, NODE_PATH=os.environ.get("NODE_PATH", "/workspace/forge/evaljs/node_modules"))
    p = subprocess.run(["node", os.path.join(here, "js_judge.js")], capture_output=True, text=True, env=env, check=True,
                       input=json.dumps({"version": "1.1", "items": items}))
    return json.loads(p.stdout)


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 20261129
    rng = random.Random(seed)
    pool = SAFE + [h for h in HAND if ok_plain(h)] + SPACED
    docs = ["\n".join(render(rng, pool, 0, "")) + "\n" for _ in range(n)]
    j11, j12 = js("1.1", docs), js("1.2", docs)
    stats = {"A": [0, 0, 0, 0, 0], "B": [0, 0, 0, 0, 0]}  # read, differ, flagged&differ, missed, false alarm
    misses = []
    py_text = []
    for d, a, b in zip(docs, j11, j12):
        try:
            py = [canon(norm_py(x)) for x in yaml.load_all(d, Loader=PairLoader)]
        except Exception:
            py = None
        if "error" in b:
            continue
        right = [canon(x) for x in b["docs"]]
        l11 = None if "error" in a else [canon(x) for x in a["docs"]]
        for key, left in (("A", py), ("B", py if py is not None and l11 is not None else None)):
            if left is None:
                continue
            st = stats[key]
            st[0] += 1
            flagged = bool(scan(d, wide=(key == "B")))
            differ = left != right or (key == "B" and l11 != right)
            st[1] += differ
            st[2] += differ and flagged
            if differ and not flagged:
                st[3] += 1
                misses.append((key, d))
            if flagged and not differ:
                st[4] += 1
                misses.append((key + " false alarm", d))
    print(f"{n} generated documents (seed {seed})")
    for key, label in (("A", "PyYAML (1.1) vs JS yaml 1.2, scan()"), ("B", "PyYAML or JS yaml 1.1 vs JS yaml 1.2, scan(--wide)")):
        r, df, ok, miss, fa = stats[key]
        print(f"[{key}] {label}: {r} read by both, {df} differ, {ok} of those flagged, {miss} missed, {fa} false alarms")
    # fix(): after quoting, both readings must agree and nothing is left to flag
    fixed_docs, changed = [], 0
    for d in docs:
        f, k = fix(d, wide=True)
        changed += k > 0
        fixed_docs.append(f)
    f11, f12 = js("1.1", fixed_docs), js("1.2", fixed_docs)
    resid = []
    still = same_py = same_js = comparable = 0
    for f, a, b in zip(fixed_docs, f11, f12):
        still += bool(scan(f, wide=True))
        if "error" in a or "error" in b:
            continue
        comparable += 1
        same_js += [canon(x) for x in a["docs"]] == [canon(x) for x in b["docs"]]
        try:
            py = [canon(norm_py(x)) for x in yaml.load_all(f, Loader=PairLoader)]
        except Exception:
            py = None
        same_py += py == [canon(x) for x in b["docs"]]
        if py != [canon(x) for x in b["docs"]] and not resid:
            resid.append(f)
    print(f"fix(): changed {changed} documents; {still} still flagged afterwards; of {comparable} fixed documents "
          f"read by all, {same_js} read the same by JS 1.1 and 1.2, {same_py} by PyYAML and JS 1.2")
    explained = 0
    bmiss = [d for k, d in misses if k == "B"]
    for d in bmiss:
        plain = [e.value for e in yaml.parse(d, Loader=yaml.SafeLoader)
                 if isinstance(e, yaml.ScalarEvent) and e.style is None]
        explained += any(r.get("t") == "float" and r.get("v") == "nan" and resolve11(v, True).type == "str"
                         for v, r in zip(plain, js_scalars(plain)))
    print(f"of the {len(bmiss)} missed in [B], {explained} contain a plain scalar that JS yaml 1.1 reads as NaN "
          f"although it is not a number (see docs/EVAL.md)")
    if os.environ.get("VERBOSE"):
        for f in resid:
            print("--- a fixed document PyYAML and JS 1.2 still read differently\n" + f)
        for key, d in misses:
            if key == "A":
                print(f"--- {key}\n{d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
