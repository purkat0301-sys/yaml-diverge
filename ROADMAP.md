# Roadmap

Ideas, not promises.

- Report merge keys (`<<`) as an optional extra, since 1.2 parsers disagree on them.
- A `--parser` switch to say which 1.1 reader you care about (PyYAML, Go `yaml.v2`, Ruby Psych) once each has an independent judge in the eval.
- Rewrite multi-line plain scalars in `fix`.
- A pre-commit hook and a GitHub Action wrapper.
- Check against a Go YAML 1.2 parser as a second strict judge.
