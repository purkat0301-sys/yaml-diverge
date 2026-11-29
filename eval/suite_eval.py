"""Document-level check on the official yaml-test-suite.

    python eval/suite_eval.py PATH_TO_yaml-test-suite

For each valid test document that both sides can read, compare the data two
ways, then see whether the scanner flagged the document:

  A. PyYAML (YAML 1.1)  vs  JS `yaml` version 1.2     -> scan(wide=False)
  B. JS `yaml` 1.1      vs  JS `yaml` version 1.2     -> scan(wide=True)

Merge keys (<<) are switched off on the JS side: they are not a scalar-type
difference and are out of scope for the scanner.
"""
from __future__ import annotations

import datetime
import json
import math
import os
import subprocess
import sys

import yaml

from yaml_diverge.core import YamlError, scan

JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "js_docs.js")


class PairMap(list):
    """A mapping kept as a list of pairs, so 0 and False stay different keys."""


class PairLoader(yaml.SafeLoader):
    pass


def _pairs(loader, node):
    return PairMap((loader.construct_object(k, deep=True), loader.construct_object(v, deep=True))
                   for k, v in node.value)


PairLoader.add_constructor("tag:yaml.org,2002:map", _pairs)


def canon(x) -> str:
    t = x[0]
    if t == "f":
        f = float(x[1])
        return "f:nan" if math.isnan(f) else f"f:{f!r}"
    if t == "l":
        return "l[" + ",".join(canon(i) for i in x[1]) + "]"
    if t == "m":
        return "m{" + ",".join(sorted(canon(k) + "=>" + canon(v) for k, v in x[1])) + "}"
    return t + ":" + json.dumps(x[1:], sort_keys=True)


def norm_py(v):
    if v is None:
        return ["n"]
    if isinstance(v, bool):
        return ["b", v]
    if isinstance(v, int):
        return ["i", str(v)]
    if isinstance(v, float):
        return ["f", repr(v)]
    if isinstance(v, str):
        return ["s", v]
    if isinstance(v, (datetime.date, datetime.datetime)):
        return ["t"]
    if isinstance(v, bytes):
        return ["y"]
    if isinstance(v, PairMap):
        return ["m", [[norm_py(k), norm_py(x)] for k, x in v]]
    if isinstance(v, (list, tuple)):
        return ["l", [norm_py(i) for i in v]]
    if isinstance(v, dict):
        return ["m", [[norm_py(k), norm_py(x)] for k, x in v.items()]]
    if isinstance(v, set):
        return ["m", [[norm_py(k), ["n"]] for k in v]]
    return ["o", str(v)]


def js(version: str, texts: list[str]):
    env = dict(os.environ, NODE_PATH=os.environ.get("NODE_PATH", "/workspace/forge/evaljs/node_modules"))
    p = subprocess.run(["node", JS], input=json.dumps({"version": version, "docs": texts}),
                       capture_output=True, text=True, env=env, check=True)
    return json.loads(p.stdout)


def main() -> int:
    root = sys.argv[1]
    names, texts = [], []
    for d, _, files in sorted(os.walk(root)):
        if "in.yaml" in files and "error" not in files:
            names.append(os.path.relpath(d, root))
            texts.append(open(os.path.join(d, "in.yaml"), encoding="utf8").read())
    j11, j12 = js("1.1", texts), js("1.2", texts)
    rows = {"A": [], "B": []}
    unreadable = 0
    for name, text, a, b in zip(names, texts, j11, j12):
        try:
            py = [canon(norm_py(d)) for d in yaml.load_all(text, Loader=PairLoader)]
        except Exception:
            py = None
        for key, left in (("A", py), ("B", None if "error" in a else [canon(d) for d in a["docs"]])):
            if left is None or "error" in b:
                continue
            right = [canon(d) for d in b["docs"]]
            try:
                flagged = bool(scan(text, wide=(key == "B")))
            except YamlError:
                continue
            rows[key].append((name, left != right, flagged))
    print(f"{len(texts)} valid test documents in the suite")
    for key, label in (("A", "PyYAML (1.1) vs JS yaml 1.2, scan()"),
                       ("B", "JS yaml 1.1 vs JS yaml 1.2, scan(--wide)")):
        r = rows[key]
        differ = [x for x in r if x[1]]
        both = sum(1 for x in differ if x[2])
        false_alarm = [x for x in r if x[2] and not x[1]]
        missed = [x for x in differ if not x[2]]
        print(f"[{key}] {label}")
        print(f"   {len(r):4d} documents both sides read")
        print(f"   {len(differ):4d} read to different data")
        print(f"   {both:4d} of those flagged by the scanner")
        print(f"   {len(missed):4d} differing documents NOT flagged: {', '.join(x[0] for x in missed[:15])}")
        print(f"   {len(false_alarm):4d} flagged documents whose data is the same: {', '.join(x[0] for x in false_alarm[:15])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
