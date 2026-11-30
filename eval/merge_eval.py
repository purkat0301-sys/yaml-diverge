"""Check scan(merge_keys=True) on generated documents that use `<<` in many ways.

    python eval/merge_eval.py [N] [SEED]

Labels come from real parsers, not from this package: a document "differs"
when PyYAML (safe_load, YAML 1.1 with merge keys) and the JS `yaml` package
in version 1.2 (core schema, no merge keys) load different data, or exactly
one of them fails. A second judge is JS `yaml` in version 1.1 with
merge keys on. Only ordinary words are used as other scalars, so any
difference comes from `<<`. The generator is mine: this shows agreement on
this mix, not how common each form is in real files.
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys

import yaml

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from suite_eval import canon, norm_py  # noqa: E402

from yaml_diverge.core import YamlError, scan  # noqa: E402

WORDS = ["app", "web", "db", "port", "name", "image", "x", "k", "mode", "env"]
MERGE_FORMS = [
    "{i}<<: *{a}",                 # block merge key
    "{i}<<: [*{a}, *{b}]",         # list of aliases
    "{i}<<: {{{w}: {w2}}}",        # inline mapping
    "{i}? <<\n{i}: *{a}",          # explicit key
    "{i}<< : *{a}",                # space before the colon
    '{i}"<<": *{a}',               # quoted: a plain string key in both
    "{i}'<<': *{a}",
    "{i}!!str <<: *{a}",           # tagged: a string key in both
    "{i}{w}: <<",                  # plain << as a value
    "{i}{w}: '<<'",
    "{i}{w}:\n{i}  - <<",          # plain << as an item
    "{i}{w}: [a, <<]",
    "{i}{w}: <<x",                 # not a merge key
    "{i}<<x: {w2}",
    "{i}<<: {w2}",                 # merge with a scalar: PyYAML fails
]


def doc(rng: random.Random) -> str:
    anchors = ["a", "b"]
    lines = [f"base_a: &a {{{rng.choice(WORDS)}: one, shared: a}}", f"base_b: &b {{{rng.choice(WORDS)}: two, shared: b}}"]
    for n in range(rng.randint(1, 3)):
        lines.append(f"item{n}:")
        used = set()
        for _ in range(rng.randint(1, 3)):
            form = rng.choice(MERGE_FORMS)
            w = rng.choice([x for x in WORDS if x not in used] or ["zz"])
            used.add(w)
            text = form.format(i="  ", a=rng.choice(anchors), b=rng.choice(anchors), w=w, w2=rng.choice(WORDS))
            if text.lstrip().startswith(("<<", "? <<", '"<<"', "'<<'", "!!str <<")):
                if "<<key" in used:
                    continue  # one merge-ish key per mapping keeps the YAML valid
                used.add("<<key")
            lines.append(text)
        lines.append(f"  last{n}: {rng.choice(WORDS)}")
    if rng.random() < 0.3:
        lines.append("flow: {<<: *a, " + rng.choice(WORDS) + ": z}")
    return "\n".join(lines) + "\n"


def js(version: str, texts: list[str], merge: bool):
    here = os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ, NODE_PATH=os.environ.get("NODE_PATH", "/workspace/forge/evaljs/node_modules"))
    p = subprocess.run(["node", os.path.join(here, "js_docs.js")], capture_output=True, text=True, env=env, check=True,
                       input=json.dumps({"version": version, "docs": texts, "merge": merge}))
    return [None if "error" in r else [canon(x) for x in r["docs"]] for r in json.loads(p.stdout)]


def py(text: str):
    try:
        return [canon(norm_py(x)) for x in yaml.safe_load_all(text)]
    except yaml.YAMLError:
        return None


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 20261130
    rng = random.Random(seed)
    docs = [doc(rng) for _ in range(n)]
    j12, j11 = js("1.2", docs, False), js("1.1", docs, True)
    rows = {"A": [0, 0, 0, 0, 0], "B": [0, 0, 0, 0, 0]}  # read, differ, flagged&differ, missed, false alarm
    examples = []
    for d, b, a in zip(docs, j12, j11):
        if b is None:
            continue  # not valid YAML 1.2
        try:
            flagged = bool(scan(d, merge_keys=True))
        except YamlError:
            continue
        for key, left in (("A", py(d)), ("B", a)):
            st = rows[key]
            st[0] += 1
            differ = left != b
            st[1] += differ
            st[2] += differ and flagged
            if differ != flagged:
                st[3 if differ else 4] += 1
                if len(examples) < 3:
                    examples.append((key, "missed" if differ else "false alarm", d))
    print(f"{n} generated documents (seed {seed}); a document is flagged when scan(merge_keys=True) reports anything")
    for key, label in (("A", "PyYAML (1.1, merge keys) vs JS yaml 1.2"), ("B", "JS yaml 1.1 (merge on) vs JS yaml 1.2")):
        r, df, ok, miss, fa = rows[key]
        print(f"[{key}] {label}: {r} documents, {df} differ, {ok} of those flagged, {miss} missed, {fa} false alarms")
    if os.environ.get("VERBOSE"):
        for key, what, d in examples:
            print(f"--- {key} {what}\n{d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
