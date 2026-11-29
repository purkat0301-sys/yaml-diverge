# Changelog

## 0.1.0 - 2026-11-29

- `scan`: list plain scalars that YAML 1.1 and YAML 1.2 read differently, with line, column, role (key / value / item), kind, and both readings.
- `--wide`: also report what looser 1.1 parsers do (`y`/`n`, `1e3`, `09:30`, `08`, `2001-1-1`, `-.6`).
- `fix`: double-quote every single-line scalar that `scan` reports; everything else stays byte for byte.
- Python API: `scan`, `fix`, `resolve11`, `resolve12`.
- Checked against PyYAML, JS `yaml` 1.1 and 1.2 and ruamel.yaml on 96,424 scalars, the official yaml-test-suite and 3,000 generated documents. See docs/EVAL.md.
