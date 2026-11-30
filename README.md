> **In YAML 1.1 the country code `NO` is `false`, the key `on:` is `true`, `22:22` is the number 1342 and `0755` is 493. In YAML 1.2 all four are what they look like. Which one is your parser using?**
> yaml-diverge lists every plain value in your YAML file that the two versions read differently, with the line and both readings, and can quote them for you.

<div align="center">

# yaml-diverge

**Find the YAML values that change meaning between YAML 1.1 and YAML 1.2.**

[![CI](https://github.com/purkat0301-sys/yaml-diverge/actions/workflows/ci.yml/badge.svg)](https://github.com/purkat0301-sys/yaml-diverge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](pyproject.toml)

<img src="docs/scan.svg" alt="yaml-diverge scan on a docker-compose style file: 22:22, NO, 0755, off, 1e3, a date, 1_000_000 and the key on" width="760">

<sub>Real output on the made-up file in <a href="examples">examples/</a>. Made with <a href="https://github.com/purkat0301-sys/readme-shots">readme-shots</a>.</sub>

</div>

---

## Why

Python's PyYAML reads YAML 1.1. Other parsers, such as the JavaScript `yaml` package, read YAML 1.2. The same file can mean different things to each: Compose ports, file modes, `on:` keys in workflows, country codes, `09:30` times. The bug shows up only when a different parser reads the file. yaml-diverge finds those values *before* that happens.

## Quick start

```bash
pip install git+https://github.com/purkat0301-sys/yaml-diverge

yaml-diverge scan docker-compose.yaml other.yaml   # exit 1 if any value is read differently
yaml-diverge scan --wide config.yaml               # also what looser 1.1 parsers do
yaml-diverge scan --merge-keys config.yaml         # also << merge keys
yaml-diverge scan --format json config.yaml        # for scripts
yaml-diverge fix config.yaml > config.fixed.yaml   # quote the risky values
yaml-diverge fix --in-place config.yaml
```

```python
from yaml_diverge import scan, fix

for f in scan(open("config.yaml").read()):
    print(f.line, f.text, f.yaml11.show(), f.yaml12.show())
```

## What it reports

| kind | example | YAML 1.1 (PyYAML) | YAML 1.2 |
|---|---|---|---|
| yes/no/on/off word | `NO`, `off`, key `on` | bool | string |
| leading-zero octal | `0755` | int 493 | int 755 |
| base-60 number | `22:22`, `1:30` | int 1342, 90 | string |
| number with underscores | `1_000_000` | int | string |
| binary | `0b101` | int 5 | string |
| exponent without a sign | `1e3`, `1.0e3` | string | float |
| `0o` octal | `0o17` | string | int 15 |
| date or time | `2001-12-14` | timestamp | string |

`--wide` adds readings from the looser 1.1 parsers: `y`/`n` letters, `1e3` as a float, `09:30`, `08`, `2001-1-1`, `-.6`.

`--merge-keys` adds `<<` keys: YAML 1.1 parsers such as PyYAML merge the aliased mapping in, a YAML 1.2 core parser keeps a key named `<<`. A plain `<<` used as a value or list item is reported too, because PyYAML cannot load it. `fix` quotes those values but never a merge key (quoting turns the merge off).

Quoted, tagged and block scalars are never reported. Duplicate keys and structure are out of scope.

## Pre-commit

```yaml
- repo: https://github.com/purkat0301-sys/yaml-diverge
  rev: <commit-sha>   # no release tags yet
  hooks:
    - id: yaml-diverge          # add  args: [--merge-keys]  to check << too
```

## Fix

<div align="center">
<img src="docs/fix.svg" alt="yaml-diverge fix quotes the eight values, and scanning the fixed file finds nothing" width="560">
</div>

`fix` wraps each reported single-line scalar in double quotes and leaves every other byte alone (comments, spacing). The result is a **string** for both versions. If you meant `0755` as a number, edit that line by hand. Multi-line plain scalars are reported but not rewritten.

## How it was checked

The scalar readings were compared with PyYAML, the JavaScript `yaml` package (versions 1.1 and 1.2) and ruamel.yaml on 96,424 strings. Whole documents were then compared on the official yaml-test-suite and on 3,000 generated documents.

<div align="center">
<img src="docs/eval.svg" alt="Evaluation excerpt: 96421 of 96421 agree with PyYAML, 96424 of 96424 with the JS yaml package in 1.2 mode, and the document checks" width="900">
</div>

- PyYAML: 96,421 / 96,421. JS `yaml` 1.2 core schema: 96,424 / 96,424.
- JS `yaml` 1.1 (for `--wide`): 95,994 / 96,419; 423 of the 425 differences are strings such as `e9` that this package reads as NaN.
- ruamel.yaml's "1.2" mode is lenient: it still reads `0b101`, `1_000` and dates the 1.1 way (355 differences). So a value like `1_000` is flagged because one real 1.2 parser disagrees with 1.1, even if ruamel does not.
- On 3,000 generated documents (mostly risky on purpose): 2,354 of 2,355 differing documents flagged, 0 false alarms; after `fix`, 0 documents flagged and 2,970 of 2,971 read the same by PyYAML and JS 1.2. The official test suite is about syntax: 3 of its 12 differing documents contain a divergent scalar and all 3 were flagged; the other 9 are syntax and tag differences that this tool does not claim.
- `--merge-keys` on 2,000 generated documents: all 1,804 that PyYAML and JS `yaml` 1.2 load differently were flagged, 0 false alarms. Against JS `yaml` in 1.1 mode the rules differ for quoted `<<` and `<<` as a value; see [docs/EVAL.md](docs/EVAL.md#4-merge-keys---merge-keys-evalmerge_evalpy-020).
- Limits: "1.1" means PyYAML by default; all inputs are made-up or from the test suite, so how common each kind is in real files is not measured. Details and the first-run failures: [docs/EVAL.md](docs/EVAL.md).

## Other tools

Found by GitHub search on 2026-11-29, not run: yamllint has a `truthy` rule for yes/no/on/off style words, and I found no tool that compares the full set of scalar readings (octal, base-60, underscores, exponents, dates) between the two versions.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). MIT licensed.
