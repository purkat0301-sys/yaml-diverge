"""Read plain YAML scalars the way YAML 1.1 and YAML 1.2 do, and compare.

The document structure (which text is a plain scalar, and whether it is a
key) comes from PyYAML's parser. What a plain scalar *means* comes from the
two resolvers below, which are written from the YAML 1.1 type repository and
the YAML 1.2 core schema. "1.1" here means "as PyYAML reads it".
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

import yaml

__all__ = ["Reading", "Finding", "resolve11", "resolve12", "scan", "fix",
           "YamlError"]


class YamlError(Exception):
    pass


@dataclass(frozen=True)
class Reading:
    type: str
    value: object

    def same(self, other: "Reading") -> bool:
        if self.type != other.type:
            return False
        a, b = self.value, other.value
        if isinstance(a, float) and isinstance(b, float):
            return (math.isnan(a) and math.isnan(b)) or a == b
        return a == b

    def show(self) -> str:
        if self.type == "null":
            return "null"
        if self.type == "str":
            return f"str {self.value!r}"
        if self.type == "error":
            return "a load error"
        if self.type == "timestamp":
            return "date/time"
        if self.type == "merge":
            return "a merge key (the aliased mapping is merged in)"
        return f"{self.type} {self.value!r}"


_NULL = re.compile(r"^(?:~|null|Null|NULL|)$")
_BOOL11 = re.compile(r"^(?:yes|Yes|YES|no|No|NO|true|True|TRUE|false|False|FALSE"
                     r"|on|On|ON|off|Off|OFF)$")
_INT11_BIN = re.compile(r"^[-+]?0b[0-1_]+$")
_INT11_OCT = re.compile(r"^[-+]?0[0-7_]+$")
_INT11_DEC = re.compile(r"^[-+]?(?:0|[1-9][0-9_]*)$")
_INT11_HEX = re.compile(r"^[-+]?0x[0-9a-fA-F_]+$")
_INT11_SEX = re.compile(r"^[-+]?[1-9][0-9_]*(?::[0-5]?[0-9])+$")
_FLOAT11 = re.compile(r"^(?:[-+]?(?:[0-9][0-9_]*)\.[0-9_]*(?:[eE][-+][0-9]+)?"
                      r"|\.[0-9][0-9_]*(?:[eE][-+][0-9]+)?)$")
_FLOAT11_SEX = re.compile(r"^[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*$")
_INF = re.compile(r"^[-+]?\.(?:inf|Inf|INF)$")
_NAN = re.compile(r"^\.(?:nan|NaN|NAN)$")
_TS11 = re.compile(
    r"^(?:[0-9]{4}-[0-9]{2}-[0-9]{2}"
    r"|[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}(?:[Tt]|[ \t]+)[0-9]{1,2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]*)?(?:[ \t]*(?:Z|[-+][0-9][0-9]?(?::[0-9][0-9])?))?)$")

_BOOL12 = re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$")
_INT12 = re.compile(r"^[-+]?[0-9]+$")
_INT12_OCT = re.compile(r"^0o[0-7]+$")
_INT12_HEX = re.compile(r"^0x[0-9a-fA-F]+$")
_FLOAT12 = re.compile(r"^[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?$")


def _inf_nan(s: str):
    if _INF.match(s):
        return Reading("float", -math.inf if s[0] == "-" else math.inf)
    if _NAN.match(s):
        return Reading("float", math.nan)
    return None


def _sex(digits: str) -> int:
    n = 0
    for part in digits.split(":"):
        n = n * 60 + int(part)
    return n


_WIDE_SEX = re.compile(r"^[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+$")
_WIDE_DEC0 = re.compile(r"^[-+]?0[0-9_]*[89][0-9_]*$")
_WIDE_DATE = re.compile(r"^[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}$")
_YN = re.compile(r"^(?:y|Y|n|N)$")
_FLOAT11_EXP = re.compile(r"^[-+]?(?:[0-9][0-9_]*)?(?:\.[0-9_]*)?[eE][-+]?[0-9]+$")


def _wide_number(s: str):
    """Looser 1.1 readings seen in other parsers: 09:30, 08, 2001-1-1."""
    if _WIDE_SEX.match(s) and not _INT11_SEX.match(s):
        v = s.replace("_", "")
        sign = -1 if v[0] == "-" else 1
        return Reading("int", sign * _sex(v.lstrip("+-")))
    if _WIDE_DEC0.match(s):
        v = s.replace("_", "")
        sign = -1 if v[0] == "-" else 1
        return Reading("int", sign * int(v.lstrip("+-")))
    if re.match(r"^[-+]\.[0-9][0-9_]*$", s):
        return Reading("float", float(s.replace("_", "")))
    if _WIDE_DATE.match(s) and not _TS11.match(s):
        return Reading("timestamp", s)
    return None


def resolve11(s: str, wide: bool = False) -> Reading:
    """What a plain scalar means in YAML 1.1.

    By default this is how PyYAML reads it. With ``wide=True`` it is how
    the wider 1.1 family reads it: also ``y``/``n`` as booleans (as the 1.1
    text lists them) and exponent floats without a dot such as ``1e3``.
    """
    if wide and _YN.match(s):
        return Reading("bool", s in "yY")
    if wide and _FLOAT11_EXP.match(s) and re.search(r"[0-9]", s.split("e")[0].split("E")[0]):
        return Reading("float", float(s.replace("_", "")))
    if wide:
        w = _wide_number(s)
        if w:
            return w
    if _NULL.match(s):
        return Reading("null", None)
    if _BOOL11.match(s):
        return Reading("bool", s.lower() in ("yes", "true", "on"))
    if (_INT11_BIN.match(s) or _INT11_OCT.match(s) or _INT11_DEC.match(s)
            or _INT11_HEX.match(s) or _INT11_SEX.match(s)):
        v = s.replace("_", "")
        sign = 1
        if v[0] == "-":
            sign, v = -1, v[1:]
        elif v[0] == "+":
            v = v[1:]
        if v in ("0b", "0x"):  # "0x_": matches the 1.1 pattern, but PyYAML cannot load it
            return Reading("error", s)
        if v == "0":
            n = 0
        elif v.startswith("0b"):
            n = int(v[2:], 2)
        elif v.startswith("0x"):
            n = int(v[2:], 16)
        elif v[0] == "0":
            n = int(v, 8)
        elif ":" in v:
            n = _sex(v)
        else:
            n = int(v)
        return Reading("int", sign * n)
    f = _inf_nan(s)
    if f:
        return f
    if _FLOAT11.match(s):
        v = s.replace("_", "")
        return Reading("float", float(v))
    if _FLOAT11_SEX.match(s):
        v = s.replace("_", "")
        sign = 1
        if v[0] in "+-":
            sign = -1 if v[0] == "-" else 1
            v = v[1:]
        n = 0.0
        for part in v.split(":"):
            n = n * 60 + float(part)
        return Reading("float", sign * n)
    if _TS11.match(s):
        return Reading("timestamp", s)
    return Reading("str", s)


def resolve12(s: str) -> Reading:
    """What a plain scalar means in the YAML 1.2 core schema."""
    if _NULL.match(s):
        return Reading("null", None)
    if _BOOL12.match(s):
        return Reading("bool", s[0] in "tT")
    if _INT12.match(s):
        return Reading("int", int(s))
    if _INT12_OCT.match(s):
        return Reading("int", int(s[2:], 8))
    if _INT12_HEX.match(s):
        return Reading("int", int(s[2:], 16))
    f = _inf_nan(s)
    if f:
        return f
    if _FLOAT12.match(s):
        return Reading("float", float(s))
    return Reading("str", s)


def _kind(s: str, r11: Reading, r12: Reading) -> str:
    if _YN.match(s):
        return "y/n letter"
    if r11.type == "bool" and r12.type == "str":
        return "yes/no/on/off word"
    if r11.type == "timestamp":
        return "date or time"
    if r11.type == "int" and ":" in s:
        return "base-60 number (1:30)"
    if r11.type == "float" and ":" in s:
        return "base-60 number (1:30.5)"
    if r11.type == "int" and "_" in s:
        return "number with underscores"
    if r11.type == "float" and "_" in s:
        return "number with underscores"
    if r11.type == "int" and re.match(r"^[-+]?0b", s):
        return "binary 0b"
    if r11.type == "int" and re.match(r"^[-+]?0[0-7_]+$", s):
        return "leading-zero octal (0777)"
    if r12.type == "int" and s.startswith("0o"):
        return "0o octal"
    if r12.type == "float" and r11.type == "str":
        return "exponent without a sign (1e3)"
    return "other"


@dataclass(frozen=True)
class Finding:
    line: int
    column: int
    start: int
    end: int
    text: str
    role: str  # "key", "value" or "item"
    kind: str
    yaml11: Reading
    yaml12: Reading
    single_line: bool


MERGE_KIND = "merge key (<<)"


def scan(source: str, wide: bool = False, merge_keys: bool = False) -> list[Finding]:
    """Find plain scalars that YAML 1.1 and YAML 1.2 read differently.

    With ``wide=True`` a scalar is also reported when the looser 1.1 reading
    (see ``resolve11``) differs from the 1.2 one.

    With ``merge_keys=True`` every plain ``<<`` mapping key is reported too:
    YAML 1.1 parsers such as PyYAML merge the aliased mapping in, while a
    YAML 1.2 core-schema parser keeps ``<<`` as an ordinary string key.
    ``fix`` never quotes these, because quoting would turn the merge off.
    A plain ``<<`` used as a value or list item is reported as well (PyYAML
    fails to load it; 1.2 reads the string); ``fix`` does quote that one.
    """
    out: list[Finding] = []
    stack: list[list] = []  # [kind, child_count]

    def role() -> str:
        if not stack:
            return "value"
        top = stack[-1]
        top[1] += 1
        if top[0] == "map":
            return "key" if top[1] % 2 == 1 else "value"
        return "item"

    try:
        for ev in yaml.parse(source, Loader=yaml.SafeLoader):
            if isinstance(ev, yaml.MappingStartEvent):
                role()
                stack.append(["map", 0])
            elif isinstance(ev, yaml.SequenceStartEvent):
                role()
                stack.append(["seq", 0])
            elif isinstance(ev, (yaml.MappingEndEvent, yaml.SequenceEndEvent)):
                stack.pop()
            elif isinstance(ev, yaml.AliasEvent):
                role()
            elif isinstance(ev, yaml.ScalarEvent):
                r = role()
                if ev.style is not None or not ev.implicit[0]:
                    continue
                if merge_keys and ev.value == "<<":
                    m = ev.start_mark
                    if r == "key":
                        out.append(Finding(
                            m.line + 1, m.column + 1, m.index, ev.end_mark.index, ev.value, r,
                            MERGE_KIND, Reading("merge", None), Reading("str", "<<"), True))
                    else:  # 1.1 resolves it to the merge tag, which PyYAML cannot build as a value
                        out.append(Finding(
                            m.line + 1, m.column + 1, m.index, ev.end_mark.index, ev.value, r,
                            "<< outside a key", Reading("error", None), Reading("str", "<<"), True))
                    continue
                r12 = resolve12(ev.value)
                readings = [resolve11(ev.value)]
                if wide:
                    readings.append(resolve11(ev.value, True))
                r11 = next((x for x in readings if not x.same(r12)), None)
                if r11 is None:
                    continue
                m = ev.start_mark
                e = ev.end_mark
                out.append(Finding(
                    m.line + 1, m.column + 1, m.index, e.index, ev.value, r,
                    _kind(ev.value, r11, r12), r11, r12,
                    m.line == e.line))
    except yaml.YAMLError as exc:
        raise YamlError(str(exc).replace("\n", " ")) from exc
    return out


def fix(source: str, findings: list[Finding] | None = None, wide: bool = False) -> tuple[str, int]:
    """Double-quote every single-line divergent plain scalar.

    Returns the new text and how many scalars were quoted. Multi-line plain
    scalars are left alone (scan still reports them), and so are merge keys.
    """
    fs = scan(source, wide) if findings is None else findings
    pieces, pos, n = [], 0, 0
    for f in sorted(fs, key=lambda x: x.start):
        if not f.single_line or f.start < pos or f.kind == MERGE_KIND:
            continue
        if source[f.start:f.end] != f.text:
            continue
        pieces.append(source[pos:f.start])
        pieces.append('"' + f.text.replace("\\", "\\\\").replace('"', '\\"') + '"')
        pos = f.end
        n += 1
    pieces.append(source[pos:])
    return "".join(pieces), n
