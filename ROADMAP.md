# Roadmap

Ideas, not promises.

- A `--parser` switch to say which 1.1 reader you care about (PyYAML, Go `yaml.v2`, Ruby Psych) once each has an independent judge in the eval.
- Rewrite multi-line plain scalars in `fix`.
- A GitHub Action wrapper (the pre-commit hook shipped in 0.2.0, as did `--merge-keys`).
- Check against a Go YAML 1.2 parser as a second strict judge.
