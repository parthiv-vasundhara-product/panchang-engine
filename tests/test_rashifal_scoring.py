"""Pure scoring-rule tests (no ephemeris, no fake adapter)."""
import itertools

import pytest

from app.rashifal import scoring as S

R = S.rules()


def houses_all(value):
    return {g: value for g in S.GRAHAS}


def signs_for(houses, natal=0):
    return {g: (h - 1 + natal) % 12 for g, h in houses.items()}


def test_rules_file_is_versioned_and_marked_unreviewed():
    assert R["version"] == "gochar-experimental-3.0.0"
    assert "UNREVIEWED" in R["status"]
    for table in R["favourableHouses"].values():
        assert table and set(table) <= set(range(1, 13))
    assert set(R["categoryWeights"]) == set(S.CATEGORIES)
    for category, weights in R["categoryWeights"].items():
        assert set(weights) <= set(S.GRAHAS[:7]) | {"nodes"}, category
        assert set(R["keyHouses"][category]) <= set(range(1, 13))


def test_sign_dignity_matches_the_states_drik_prints_for_11_dec_2026():
    # Drik "Residing in": Sun friend, Moon neutral, Mars friend, Mercury neutral, Jupiter friend, Venus own, Saturn neutral
    state = {"sun": (7, "friend"), "moon": (8, "neutral"), "mars": (4, "friend"), "mercury": (7, "neutral"),
             "jupiter": (4, "friend"), "venus": (6, "own"), "saturn": (11, "neutral")}
    for graha, (sign, expected) in state.items():
        assert S.dignity(graha, sign) == expected, graha


@pytest.mark.parametrize("graha,exalt,debil", [(g, R["exaltationSign"][g], R["debilitationSign"][g])
                                               for g in R["exaltationSign"]])
def test_exaltation_and_debilitation_are_opposite_signs(graha, exalt, debil):
    assert (exalt - debil) % 12 == 6
    assert S.dignity(graha, exalt) == "exalted" and S.dignity(graha, debil) == "debilitated"


def test_nodes_have_no_dignity():
    assert S.dignity("rahu", 3) == "" and S.dignity("ketu", 9) == ""


@pytest.mark.parametrize("graha", ["sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "nodes"])
def test_house_value_is_zero_mean_over_the_twelve_houses(graha):
    values = [S.house_value(graha, h) for h in range(1, 13)]
    assert sum(values) == pytest.approx(0.0, abs=1e-9)
    assert max(values) <= 1.0 and min(values) >= -1.0


def test_retrograde_and_combustion_attenuate_the_contribution():
    base = S.contribution("jupiter", 2, 3, False, False)["contribution"]
    assert S.contribution("jupiter", 2, 3, True, False)["contribution"] == pytest.approx(base * R["retrogradeFactor"])
    assert S.contribution("jupiter", 2, 3, False, True)["contribution"] == pytest.approx(
        base * R["combustion"]["factor"])


def test_combustion_orbs_and_the_retrograde_orb_of_mercury():
    lon = {"sun": 100.0, "mercury": 113.0}
    assert S.combust_flags(lon, {"mercury": False})["mercury"] is True       # 13 < 14 direct
    assert S.combust_flags(lon, {"mercury": True})["mercury"] is False       # 13 > 12 retrograde
    assert S.combust_flags({"sun": 359.0, "venus": 5.0}, {})["venus"] is True   # wraps across 0 degrees
    assert S.combust_flags({"sun": 0.0, "venus": 20.0}, {})["venus"] is False


def test_aspects_follow_the_graha_specific_drishti():
    houses = {g: 1 for g in S.GRAHAS}
    houses.update(jupiter=1, saturn=8, mars=3)
    hits = {(h["from"], h["aspect"]): h["toHouse"] for h in S.aspect_hits(houses)}
    assert hits[("jupiter", 5)] == 5 and hits[("jupiter", 7)] == 7 and hits[("jupiter", 9)] == 9
    assert {hits[("saturn", 3)], hits[("saturn", 7)], hits[("saturn", 10)]} == {10, 2, 5}
    assert {hits[("mars", 4)], hits[("mars", 7)], hits[("mars", 8)]} == {6, 9, 10}
    assert hits[("sun", 7)] == 7


def test_rahu_and_ketu_are_one_combined_vote():
    houses = {g: 1 for g in S.GRAHAS}
    houses.update(rahu=3, ketu=9)
    out = S.category_score("career", houses, signs_for(houses), {}, {})
    assert [d["graha"] for d in out["drivers"]].count("nodes") <= 1
    assert all(d["graha"] not in ("rahu", "ketu") for d in out["drivers"])


def test_score_range_and_all_bands_are_reachable():
    import random
    rng = random.Random(20261211)
    for category in S.CATEGORIES:
        seen = set()
        low, high = 100, 0
        for _ in range(4000):
            houses = {g: rng.randint(1, 12) for g in S.GRAHAS}
            houses["ketu"] = (houses["rahu"] + 5) % 12 + 1          # Ketu is always opposite Rahu
            sc = S.category_score(category, houses, signs_for(houses), {}, {})["score"]
            seen.add(S.band(sc)); low, high = min(low, sc), max(high, sc)
        assert seen == {0, 1, 2}, (category, seen)
        assert low <= 25 and high >= 75, (category, low, high)
    b = S.rules()["bands"]
    assert S.band(b["supportiveMin"] - 1) == 1 and S.band(b["supportiveMin"]) == 0
    assert S.band(b["challengingBelow"]) == 1 and S.band(b["challengingBelow"] - 1) == 2


def test_scores_are_bounded_by_the_configured_clamp():
    s = R["score"]
    for combo in itertools.product((1, 6), repeat=3):
        houses = {g: combo[i % 3] for i, g in enumerate(S.GRAHAS)}
        for category in S.CATEGORIES:
            sc = S.category_score(category, houses, signs_for(houses), {}, {})["score"]
            assert s["min"] <= sc <= s["max"]


@pytest.mark.parametrize("value,expected", [(50.5, 51), (49.5, 50), (50.49, 50), (0.5, 1), (99.5, 100)])
def test_rounding_is_half_up_not_bankers(value, expected):
    assert S.round_half_up(value) == expected


def test_house_and_sign_helpers_wrap_correctly():
    assert S.sign_index(0.0) == 0 and S.sign_index(29.999999) == 0 and S.sign_index(30.0) == 1
    assert S.sign_index(359.9999999) == 11 and S.sign_index(360.0) == 0
    assert S.house_from(5, 5) == 1 and S.house_from(0, 11) == 2 and S.house_from(11, 0) == 12


def test_saturn_flags_sade_sati_ashtama_and_kantaka():
    base = {g: 1 for g in S.GRAHAS}
    assert S.saturn_flags({**base, "saturn": 12}) == [{"type": "sade_sati", "phase": "rising"}]
    assert S.saturn_flags({**base, "saturn": 1}) == [{"type": "sade_sati", "phase": "peak"}]
    assert S.saturn_flags({**base, "saturn": 2}) == [{"type": "sade_sati", "phase": "setting"}]
    assert S.saturn_flags({**base, "saturn": 8}) == [{"type": "ashtama_shani"}]
    assert {"type": "kantaka_shani"} in S.saturn_flags({**base, "saturn": 7})
    assert S.saturn_flags({**base, "saturn": 3}) == []


# ---- vedha (ruleset 3.0.0) -------------------------------------------------------------------

def test_vedha_table_is_symmetric_in_structure_and_points_to_other_houses():
    v = S.rules()["vedha"]["pairs"]
    for graha, table in v.items():
        fav = set(S.rules()["favourableHouses"][graha])
        assert {int(h) for h in table} == fav, graha          # one vedha house per favourable house
        assert all(1 <= t <= 12 and int(h) != t for h, t in table.items())


def _houses(**kw):
    base = {g: 7 for g in S.GRAHAS}          # everything in house 7 unless overridden
    base.update(kw)
    return base


def test_sun_in_third_is_obstructed_by_a_graha_in_the_ninth():
    houses = _houses(sun=3, mars=9)
    assert S.vedha_by("sun", 3, houses) == "mars"
    assert S.vedha_by("sun", 3, _houses(sun=3)) is None


def test_sun_saturn_and_moon_mercury_never_obstruct_each_other():
    assert S.vedha_by("sun", 3, _houses(sun=3, saturn=9)) is None
    assert S.vedha_by("saturn", 3, _houses(saturn=3, sun=12)) is None
    assert S.vedha_by("moon", 1, _houses(moon=1, mercury=5)) is None
    assert S.vedha_by("mercury", 2, _houses(mercury=2, moon=5)) is None
    assert S.vedha_by("moon", 1, _houses(moon=1, jupiter=5)) == "jupiter"


def test_unfavourable_houses_have_no_vedha():
    assert S.vedha_by("sun", 8, _houses(sun=8, mars=2)) is None


def test_vedha_cancels_the_favourable_value_but_not_dignity():
    free = S.contribution("sun", 3, 7, False, False)                    # Sun in Scorpio: friend
    blocked = S.contribution("sun", 3, 7, False, False, vedha="mars")
    assert free["contribution"] > blocked["contribution"]
    assert blocked["contribution"] == pytest.approx(S.rules()["dignityAdjustment"]["friend"])
    assert blocked["vedhaBy"] == "mars"


def test_vedha_lowers_the_category_score():
    base = _houses(sun=3, saturn=3, mars=3, mercury=3, jupiter=11, venus=11, moon=3, rahu=3, ketu=9)
    obstructed = dict(base, jupiter=9)           # Mars-in-3 vedha house is 12; Sun's is 9
    a = S.category_score("career", base, signs_for(base), {}, {})
    b = S.category_score("career", obstructed, signs_for(obstructed), {}, {})
    assert b["score"] <= a["score"]
