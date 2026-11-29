import math

import pytest

from yaml_diverge import Reading, fix, resolve11, resolve12, scan
from yaml_diverge.core import YamlError

R = Reading


@pytest.mark.parametrize("s,want", [
    ("no", R("bool", False)), ("NO", R("bool", False)), ("On", R("bool", True)), ("off", R("bool", False)),
    ("Yes", R("bool", True)), ("true", R("bool", True)), ("y", R("str", "y")), ("n", R("str", "n")),
    ("0777", R("int", 511)), ("0755", R("int", 493)), ("0", R("int", 0)), ("-12", R("int", -12)),
    ("0x1F", R("int", 31)), ("0b101", R("int", 5)), ("1_000", R("int", 1000)),
    ("1:30", R("int", 90)), ("22:22", R("int", 1342)), ("12:30:45", R("int", 45045)),
    ("09:30", R("str", "09:30")), ("08", R("str", "08")),
    ("1e3", R("str", "1e3")), ("1.0e3", R("str", "1.0e3")), ("1.0e+3", R("float", 1000.0)), ("1.5", R("float", 1.5)),
    ("-.6", R("str", "-.6")), (".5", R("float", 0.5)),
    ("~", R("null", None)), ("null", R("null", None)), ("Null", R("null", None)),
    ("2001-12-14", R("timestamp", "2001-12-14")), ("0o17", R("str", "0o17")), ("abc", R("str", "abc")),
])
def test_yaml11_reading(s, want):
    assert resolve11(s).same(want)


@pytest.mark.parametrize("s,want", [
    ("no", R("str", "no")), ("On", R("str", "On")), ("true", R("bool", True)), ("True", R("bool", True)),
    ("0777", R("int", 777)), ("0o17", R("int", 15)), ("0x1F", R("int", 31)), ("0b101", R("str", "0b101")),
    ("1_000", R("str", "1_000")), ("1:30", R("str", "1:30")), ("1e3", R("float", 1000.0)),
    ("1.0e3", R("float", 1000.0)), (".5", R("float", 0.5)), ("5.", R("float", 5.0)), ("-.6", R("float", -0.6)),
    ("2001-12-14", R("str", "2001-12-14")), ("~", R("null", None)), ("nULL", R("str", "nULL")),
])
def test_yaml12_reading(s, want):
    assert resolve12(s).same(want)


def test_inf_and_nan_are_the_same_in_both():
    assert resolve11(".inf").same(resolve12(".inf"))
    assert math.isnan(resolve12(".NaN").value) and resolve11(".NaN").same(resolve12(".NaN"))


def test_wide_adds_the_looser_readings():
    assert resolve11("y", wide=True).same(R("bool", True))
    assert resolve11("1e3", wide=True).same(R("float", 1000.0))
    assert resolve11("09:30", wide=True).same(R("int", 570))
    assert resolve11("08", wide=True).same(R("int", 8))
    assert resolve11("-.6", wide=True).same(R("float", -0.6))
    assert resolve11("2001-1-1", wide=True).type == "timestamp"


def test_scan_finds_keys_values_and_items():
    got = {(f.text, f.role) for f in scan("on: yes\nlist:\n  - no\n  - 22:22\nflow: [off, 3]\n")}
    assert got == {("on", "key"), ("yes", "value"), ("no", "item"), ("22:22", "item"), ("off", "item")}


def test_scan_gives_positions():
    f = scan("a: 1\nb: NO\n")[0]
    assert (f.line, f.column, f.text) == (2, 4, "NO")


def test_quoted_tagged_and_block_scalars_are_left_alone():
    src = 'a: "no"\nb: \'on\'\nc: !!str yes\nd: |\n  no\ne: >\n  off\n'
    assert scan(src) == []


def test_anchors_and_aliases():
    src = "a: &x no\nb: *x\n"
    assert [f.text for f in scan(src)] == ["no"]


def test_comments_and_urls_are_not_scalars():
    assert scan("a: https://x.example/a:b # no\nb: x#no\n") == []


def test_multiple_documents():
    assert [f.line for f in scan("a: no\n---\nb: on\n")] == [1, 3]


def test_multiline_plain_scalar_is_folded_and_not_fixable():
    src = "a: 1\n    2\n"
    assert scan(src) == []  # "1 2" is a string in both
    f = scan("a: no\n  more\n") 
    assert f == []  # "no more" is a string in both


def test_same_in_both_versions_is_silent():
    assert scan("a: 1\nb: true\nc: 1.5\nd: text\ne: ~\nf: 0\ng: 0x1F\nh: 12\n") == []


def test_merge_key_is_not_reported():
    assert scan("a: &x {k: 1}\nb:\n  <<: *x\n") == []


def test_invalid_yaml_raises():
    with pytest.raises(YamlError):
        scan("a: [1, 2\n")


def test_wide_flag_changes_what_is_reported():
    assert scan("a: y\nb: 09:30\n") == []
    assert [f.text for f in scan("a: y\nb: 09:30\n", wide=True)] == ["y", "09:30"]


def test_wide_still_reports_pyyaml_differences():
    assert [f.text for f in scan("a: -.6\n", wide=False)] == ["-.6"]
    assert [f.text for f in scan("a: -.6\n", wide=True)] == ["-.6"]


def test_fix_quotes_and_keeps_the_rest_byte_for_byte():
    src = "# top\non:\n  x: NO   # why\nlist: [off, 3]\nname: ok\n"
    new, n = fix(src)
    assert n == 3
    assert new == '# top\n"on":\n  x: "NO"   # why\nlist: ["off", 3]\nname: ok\n'
    assert scan(new) == []


def test_fix_is_idempotent():
    new, _ = fix("a: no\nb: 22:22\n")
    assert fix(new) == (new, 0)


def test_fix_makes_both_readings_a_string():
    import yaml
    new, _ = fix("country: NO\n")
    assert yaml.safe_load(new) == {"country": "NO"}


def test_fix_skips_multiline_but_scan_still_sees_nothing_to_fix():
    new, n = fix("a: 12:30\nb: x\n  y\n")
    assert n == 1 and new.endswith("b: x\n  y\n")


def test_kinds():
    kinds = {f.text: f.kind for f in scan("a: NO\nb: 0777\nc: 1:30\nd: 1_0\ne: 1e3\nf: 2001-12-14\n")}
    assert kinds["NO"].startswith("yes/no") and "octal" in kinds["0777"] and "base-60" in kinds["1:30"]
    assert "underscores" in kinds["1_0"] and "exponent" in kinds["1e3"] and "date" in kinds["2001-12-14"]
