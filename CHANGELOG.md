# Changelog

## 0.2.0 - 2026-11-30

- `scan --merge-keys` (Python: `scan(..., merge_keys=True)`): report plain `<<` merge keys, which YAML 1.1 merges and YAML 1.2 keeps as a key. A plain `<<` used as a value or list item is reported as well, because PyYAML cannot load it.
- `fix` never quotes a merge key (that would turn the merge off); it does quote `<<` values and items.
- `.pre-commit-hooks.yaml` with a `yaml-diverge` hook.
- `eval/merge_eval.py`: 2,000 generated documents judged by PyYAML and JS `yaml` 1.2: 1,804 of 1,804 differing documents flagged, 0 false alarms. See docs/EVAL.md section 4.
- `eval/js_docs.js` takes an optional `"merge": true`; the earlier evals still run with merges off.

## 0.1.0 - 2026-11-29

- `scan`: list plain scalars that YAML 1.1 and YAML 1.2 read differently, with line, column, role (key / value / item), kind, and both readings.
- `--wide`: also report what looser 1.1 parsers do (`y`/`n`, `1e3`, `09:30`, `08`, `2001-1-1`, `-.6`).
- `fix`: double-quote every single-line scalar that `scan` reports; everything else stays byte for byte.
- Python API: `scan`, `fix`, `resolve11`, `resolve12`.
- Checked against PyYAML, JS `yaml` 1.1 and 1.2 and ruamel.yaml on 96,424 scalars, the official yaml-test-suite and 3,000 generated documents. See docs/EVAL.md.
