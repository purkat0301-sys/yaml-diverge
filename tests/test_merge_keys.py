from yaml_diverge import fix, scan
from yaml_diverge.cli import main

DOC = """base: &b {port: 80}
web:
  <<: *b
  name: web
flow: {<<: [*b], x: 1}
quoted:
  "<<": *b
tagged:
  !!str <<: *b
list:
  - <<
"""


def test_off_by_default():
    assert scan(DOC) == []


def test_reports_plain_merge_keys_only():
    found = scan(DOC, merge_keys=True)
    assert [(f.line, f.column, f.role, f.kind) for f in found] == [
        (3, 3, "key", "merge key (<<)"), (5, 8, "key", "merge key (<<)"), (11, 5, "item", "<< outside a key")]
    assert found[0].yaml11.show().startswith("a merge key") and found[0].yaml12.show() == "str '<<'"


def test_merge_keys_mix_with_other_findings():
    found = scan("a: &a {k: v}\nb:\n  <<: *a\n  on: NO\n", merge_keys=True)
    assert [f.text for f in found] == ["<<", "on", "NO"]


def test_fix_leaves_merge_keys_alone():
    src = "a: &a {k: v}\nb:\n  <<: *a\n  c: off\n"
    new, n = fix(src, findings=scan(src, merge_keys=True))
    assert n == 1 and new == src.replace("off", '"off"')


def test_cli_flag(tmp_path, capsys):
    f = tmp_path / "m.yaml"
    f.write_text("a: &a {k: v}\nb:\n  <<: *a\n")
    assert main(["scan", str(f)]) == 0
    capsys.readouterr()
    assert main(["scan", "--merge-keys", str(f)]) == 1
    out = capsys.readouterr().out
    assert "m.yaml:3:3: '<<' (key) - merge key (<<)" in out and "YAML 1.2 reads str '<<'" in out


def test_pre_commit_hook_file():
    import pathlib
    text = (pathlib.Path(__file__).parent.parent / ".pre-commit-hooks.yaml").read_text()
    assert "entry: yaml-diverge scan" in text and "types: [yaml]" in text


def test_plain_merge_word_as_value_or_item():
    src = "k: <<\nl:\n  - <<\n"
    found = scan(src, merge_keys=True)
    assert [(f.role, f.kind, f.yaml11.show()) for f in found] == [("value", "<< outside a key", "a load error"), ("item", "<< outside a key", "a load error")]
    new, n = fix(src, findings=found)
    assert n == 2 and new == 'k: "<<"\nl:\n  - "<<"\n'
    assert scan(new, merge_keys=True) == []
