import json

from yaml_diverge.cli import main


def test_scan_exit_codes(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_text("country: NO\n")
    ok = tmp_path / "ok.yaml"
    ok.write_text("country: Norway\n")
    assert main(["scan", str(bad)]) == 1
    out = capsys.readouterr().out
    assert "bad.yaml:1:10" in out and "YAML 1.1 reads bool False" in out
    assert main(["scan", str(ok)]) == 0
    assert main(["scan", str(tmp_path / "missing.yaml")]) == 2


def test_scan_json(tmp_path, capsys):
    f = tmp_path / "a.yaml"
    f.write_text("a: on\n")
    assert main(["scan", "--format", "json", str(f)]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data[0]["text"] == "on" and data[0]["yaml12"] == "str 'on'"


def test_invalid_yaml_is_exit_2(tmp_path, capsys):
    f = tmp_path / "a.yaml"
    f.write_text("a: [1\n")
    assert main(["scan", str(f)]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_fix_prints_or_rewrites(tmp_path, capsys):
    f = tmp_path / "a.yaml"
    f.write_text("a: no\n")
    assert main(["fix", str(f)]) == 0
    assert capsys.readouterr().out == 'a: "no"\n'
    assert f.read_text() == "a: no\n"
    assert main(["fix", "--in-place", str(f)]) == 0
    assert f.read_text() == 'a: "no"\n'


def test_scan_reads_stdin(monkeypatch, capsys):
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO("a: off\n"))
    assert main(["scan", "-"]) == 1
