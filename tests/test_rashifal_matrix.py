"""Hand-derived Jyotish cases and the generated validation matrix staying in sync with the code.

The literal expectations come from validation/reference/jyotish_hand_cases.json (counted by hand / standard tables), so they
are not a second implementation of the engine's own formulas. They prove code == hand derivation, not Jyotish correctness.
"""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from app.rashifal import engine as E
from app.rashifal import scoring as S

ROOT = Path(__file__).resolve().parents[1]
HAND = json.loads((ROOT / "validation" / "reference" / "jyotish_hand_cases.json").read_text(encoding="utf-8"))
DOC = ROOT / "docs" / "RASHIFAL_JYOTISH_VALIDATION_MATRIX.md"
SIGNS = list(E.SIGN_NAMES["en"])


def _generator():
    spec = importlib.util.spec_from_file_location("gen_jyotish_matrix", ROOT / "validation" / "gen_jyotish_matrix.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("case", HAND["houses"], ids=lambda c: f"{c['moon']}-{c['graha_in']}")
def test_house_from_matches_hand_count(case):
    assert S.house_from(SIGNS.index(case["graha_in"]), SIGNS.index(case["moon"])) == case["house"]


@pytest.mark.parametrize("case", HAND["dignity"], ids=lambda c: f"{c['graha']}-{c['sign']}")
def test_dignity_matches_hand_table(case):
    assert S.dignity(case["graha"], SIGNS.index(case["sign"])) == case["state"]


@pytest.mark.parametrize("case", HAND["aspects"], ids=lambda c: f"{c['graha']}-h{c['from_house']}")
def test_aspect_targets_match_hand_count(case):
    houses = {g: 1 for g in S.GRAHAS}
    houses[case["graha"]] = case["from_house"]
    got = [h["toHouse"] for h in S.aspect_hits(houses) if h["from"] == case["graha"]]
    assert got == case["targets"]


@pytest.mark.parametrize("case", HAND["favourable"], ids=lambda c: f"{c['graha']}-h{c['house']}")
def test_favourable_lists_match_hand_cases(case):
    assert (case["house"] in S.rules()["favourableHouses"][case["graha"]]) is case["favourable"]


def _normalise(text):
    return text.replace("\r\n", "\n").rstrip("\n")


def test_committed_matrix_matches_what_the_generator_produces_from_the_current_ruleset():
    fresh = _generator().build()
    assert _normalise(DOC.read_text(encoding="utf-8")) == _normalise(fresh), (
        "docs/RASHIFAL_JYOTISH_VALIDATION_MATRIX.md is stale; run .venv/Scripts/python.exe validation/gen_jyotish_matrix.py")


def test_matrix_mentions_the_active_ruleset_version_and_has_no_failed_cases():
    text = DOC.read_text(encoding="utf-8")
    assert S.rules()["version"] in text
    assert "| FAIL |" not in text
    assert "APPROVED" not in text.split("## 12.")[0].replace("APPROVED / NEEDS_REVISION / REJECTED", "")


def test_every_markdown_table_has_consistent_column_counts():
    lines = DOC.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and re.fullmatch(r"\|(-+\|)+", lines[i + 1]):
            cols = lines[i].count("|") - 1
            assert lines[i + 1].count("|") - 1 == cols, lines[i]
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                assert lines[j].count("|") - 1 == cols, (j + 1, lines[j][:80])
                j += 1
            i = j
        else:
            i += 1


def test_matrix_contains_all_three_language_templates_for_every_category_and_band():
    text = DOC.read_text(encoding="utf-8")
    for lang in ("en", "hi", "gu"):
        for category in E.CATEGORY_COPY[lang]:
            for sentence in E.CATEGORY_COPY[lang][category]:
                assert sentence in text
        for sentence in E.GENERAL_COPY[lang]:
            assert sentence in text
