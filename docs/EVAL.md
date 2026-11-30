# How yaml-diverge was checked

Short version: the two readers of a plain scalar (YAML 1.1 and YAML 1.2) were compared with real parsers on 96,424 scalars, then the whole tool was run on 308 official test documents and 3,000 generated documents. The numbers below are copied from [eval-output.txt](eval-output.txt), which is the saved output of the three scripts in [`eval/`](../eval).

## What "1.1" and "1.2" mean here

- **YAML 1.2** is the *core schema* from the 1.2 spec: `true/True/TRUE/false/...` booleans, decimal ints, `0o17` octal, `0x1F` hex, floats with an optional exponent, `~`/`null`. Nothing else is special.
- **YAML 1.1** is **as PyYAML reads it** (the default). The 1.1 family is not uniform, so `--wide` adds what other 1.1 parsers do on top: `y`/`n`, `1e3`, `09:30`, `08`, `2001-1-1`, `-.6`. With `--wide` a scalar is reported if *either* 1.1 reading differs from the 1.2 one.

Structure (what is a plain scalar, is it a key) comes from PyYAML's parser. Only the *meaning* of a plain scalar is computed by this project's own resolvers.

## 1. Resolvers against real parsers (`eval/resolver_eval.py`)

Each string is put in a one-item list and read by the judge; the judge's type and value is compared with ours. 106 hand-picked edge cases plus random strings built from digits, `_ : . + -`, `e x b o`, and the words `yes no on off true null inf nan` (seed 20261129): 96,424 strings.

| judge | agree | note |
|---|---|---|
| PyYAML 6.0.4 | 96,421 / 96,421 | judge rejected 3 strings |
| JS `yaml` 2.9.1, version 1.2 (core schema) | 96,424 / 96,424 | |
| JS `yaml` 2.9.1, version 1.1, vs `--wide` | 95,994 / 96,419 | 423 of the 425 differences are strings like `e9`, `E0` or `.` that this judge reads as **NaN** (a judge bug; not copied). The other 2 are forms like `._3`. |
| ruamel.yaml 0.19.1, version 1.2 | 96,062 / 96,417 | see below |

**ruamel.yaml in "1.2" mode is not strict 1.2.** It still reads `0b101`, `1_000`, `1__0` and dates such as `2001-12-14` the 1.1 way (355 differences, all of this kind). That is why the strict 1.2 judge is the JS package, and why this tool reports `1_000` and dates as differences: a file using them is read differently by at least one real YAML 1.2 parser. If your only 1.2 parser is ruamel, those particular reports may not matter to you.

Limits: one random generator (mine) produced the strings, so the mix of forms is my choice. Strings containing spaces were only tested as date-times.

## 2. Official yaml-test-suite (`eval/suite_eval.py`)

The [yaml-test-suite](https://github.com/yaml/yaml-test-suite) (MIT, tag `data-2022-01-17`, kept outside this repo) has 308 valid documents. The test is: read each document with both sides, compare the data (normalised, so `0` and `False` stay different keys), and see whether `scan()` flagged it.

| comparison | read by both | read differently | flagged | not flagged | flagged but same |
|---|---|---|---|---|---|
| A. PyYAML (1.1) vs JS `yaml` 1.2, `scan()` | 239 | 12 | 3 | 9 | 0 |
| B. JS `yaml` 1.1 vs 1.2, `scan(wide=True)` | 254 | 7 | 7 | 0 | 0 |

The suite is about syntax, not scalar types, so few documents are in scope. The 9 "not flagged" in A are differences that are *not* about how a plain scalar is typed (`?foo` flow keys, `!!omap`, `! 12` tags, trailing spaces in block scalars, an anchor with a colon in its name, and aliases used as complex keys): `652Z, HM87/01, J7PZ, JEF9/02, L24T/01, S4JQ, UKK6/02, X38W, Y2GN`. They are parser differences, not 1.1-vs-1.2 scalar readings, and this tool does not claim them.

## 3. Generated documents, scan and fix (`eval/synth_eval.py`)

3,000 random config-like documents (nested maps, block lists, flow lists; scalars from a pool that is **mostly risky on purpose**, so the "differ" rate of about 80% says nothing about real files).

| | read by both | differ | flagged | missed | false alarms |
|---|---|---|---|---|---|
| A. PyYAML vs JS 1.2, `scan()` | 2,964 | 2,355 | 2,354 | 1 | 0 |
| B. PyYAML or JS 1.1 vs JS 1.2, `scan(--wide)` | 2,641 | 2,160 | 2,139 | 21 | 0 |

- The 1 miss in A is a document with two keys `.NaN` and `.nan`. A JS map merges them into one key; the comparison does not. A comparison artefact.
- The 21 misses in B each contain a plain scalar that JS `yaml` 1.1 reads as NaN although it is not a number (the judge bug above), so the documents differ for a reason we do not copy.
- `fix()` (with `--wide`): 2,496 documents changed; **0 still flagged afterwards**; of 2,971 fixed documents readable by all, PyYAML and JS 1.2 now read **2,970** the same (the one left is the `.NaN`/`.nan` document), JS 1.1 and JS 1.2 read 2,799 the same (the rest again involve the NaN judge bug).

## 4. Merge keys, `--merge-keys` (`eval/merge_eval.py`, 0.2.0)

Run once on 2026-11-30 (北京时间 13:33) after the feature was written: 2,000 generated documents (seed 20261130) that use `<<` in 15 ways (block, flow, list of aliases, inline mapping, `? <<`, quoted, tagged `!!str`, as a value, as a list item, `<<x`, merge with a scalar). Every other scalar is an ordinary word, so a difference can only come from `<<`. Labels are what real parsers load, not my own: a document differs when the two judges load different data or only one fails.

| judges | differ | flagged | missed | false alarms |
|---|---|---|---|---|
| PyYAML 6 `safe_load` (1.1, merges) vs JS `yaml` 2.9.1 version 1.2 | 1,804 of 2,000 | 1,804 | 0 | 0 |
| JS `yaml` 2.9.1 version 1.1 with `merge: true` vs version 1.2 | 1,688 of 2,000 | 1,628 | 60 | 176 |

The second row is a different 1.1 reader, and every mismatch has one of two causes. All 60 misses contain a **quoted or `!!str`-tagged** `<<` key, which JS `yaml` 1.1 still merges but PyYAML and the 1.1 merge-key spec treat as a plain string key; these are not reported. All 176 "false alarms" contain a plain `<<` **value or list item**, which PyYAML cannot load (it resolves to the merge tag) while JS `yaml` 1.1 reads the string `<<`; yaml-diverge reports those because PyYAML is the default "1.1" here. Output: [eval-output.txt](eval-output.txt). The generator is mine, so this shows agreement on this mix of forms, not how common they are.

## What this does not cover

- Only **plain** scalars. Quoted, tagged and block scalars are never reported.
- Only the scalar *type and value*. Merge keys `<<` are only reported with `--merge-keys` (section 4); many 1.2 parsers still support them as an option. Duplicate keys, tags, anchors and structure differences are out of scope.
- Parsers other than PyYAML, JS `yaml` and (as a lenient judge) ruamel were not run. Go and Ruby readers of 1.1 differ from PyYAML in places (for example `y`/`n`); `--wide` is a best effort, judged only by JS `yaml` 1.1.
- Timestamps are compared only as "is a timestamp", never by value.
- `fix` always makes the value a **string**. If you really wanted `0755` as an octal number, change the file by hand.
- All inputs are made-up or from the test suite. No evaluation on real-world configuration files was done, so how common each kind of divergence is in practice is not measured.

## First-run failures and what changed

1. The first resolver run compared strings ending in `:` that were really mappings. That was my harness; fixed the harness.
2. ruamel.yaml's 1.2 mode turned out lenient (above), so I added the JS `yaml` package as a strict 1.2 judge and as a second 1.1 judge.
3. A bug I found reading the first CLI output: `On`/`ON`/`Off` booleans were computed from the first letter and read wrong. Fixed to compare the lower-cased word.
4. `yaml-test-suite` document RZT7 (`Time: 2001-11-23 15:01:42 -5`) was not flagged: my timestamp pattern did not allow a space before the offset. Fixed; spaced date-times were added to the hand-picked cases.
5. The generated-document run crashed on `0x_` (matches the 1.1 int pattern, but PyYAML cannot load it). It is now reported as "a load error".
6. `--wide` first matched JS 1.1 on 19,121 of 19,285 strings in a 20,000-string run. I added `09:30`, `08`, `2001-1-1` and `-.6` after seeing the differences. I then found `--wide` was not a superset of the default (`-.6` is a string for PyYAML but a float for JS) and made it the union of both readings. That alone fixed 929 documents in the `fix` check.
7. The suite comparison first used Python dicts, which treat `0` and `False` as one key; replaced by an ordered list of pairs.
8. I removed `<<` (merge key) from the reported kinds after reasoning that it is not a scalar-type difference. In 0.2.0 it came back as the opt-in `--merge-keys`.
9. 0.2.0: while writing the merge-key tests I found that PyYAML cannot load a plain `<<` used as a value or list item, so `--merge-keys` reports those too (and `fix` quotes them).
