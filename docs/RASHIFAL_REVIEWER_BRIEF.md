# Rashifal: brief for the Jyotish reviewer

Ruleset reviewed: `gochar-experimental-3.0.0` (`app/rashifal/rules/gochar_v3.json`). Status of every rule: **UNREVIEWED**.
Date written: 2026-12-12. Prepared for a qualified Jyotish reviewer who has not seen the code.

## 1. What this product is

A daily and weekly **Moon-sign (Chandra Rashi) Gochar** reading for the 12 signs, in English, Hindi and Gujarati. It is
general, not a personal horoscope: no birth chart, no dasha, no lagna. The engine places the nine grahas in the sidereal
zodiac (Lahiri), counts whole-sign houses from the Moon sign, applies the rules below, and produces four 0-100 scores
(love, career, health, money) plus short text.

The astronomy (planet positions, sign changes, retrograde status) was compared with Drik Panchang and matches; that is a
separate question and **not** what you are asked to judge. You are asked to judge the **interpretation rules**.

## 2. What we need from you

For each item in section 4, one decision: `APPROVED`, `NEEDS_REVISION` (say what to change) or `REJECTED`. For each, give the
tradition you apply and a reference (text and verse, or your own practice). We have not read any primary text, so no rule
here carries a verse citation. Please do not assume anything is correct because it is written down.

You are **not** asked to approve the astronomy, the code, or the app design.

## 3. Where to record answers

`docs/RASHIFAL_JYOTISH_VALIDATION_MATRIX.md` has one row per rule with empty "Reviewer / date / comment" columns and a sign-off
table at the end (section 12). Fill those in, or reply in any format that names the rule ID (for example `VD-SUN-3`,
`GH-JUPITER`, `DG-ENEMY`, `SC-LOVE`, `TX-CAREER-MIXED`). The IDs exist only in the document for now.

## 4. Review order (most important first)

1. **Basis and conventions.** Moon sign as the reference; whole-sign houses from the Moon; sidereal Lahiri; mean nodes; the
   day running from sunrise to next sunrise; a day split where a graha changes sign and scored by time weight; weekly =
   plain average of seven days. Is each acceptable for a general daily Rashifal?
2. **Favourable houses from the Moon** (matrix section 2). Sun 3, 6, 10, 11; Moon 1, 3, 6, 7, 10, 11; Mars 3, 6, 11;
   Mercury 2, 4, 6, 8, 10, 11; Jupiter 2, 5, 7, 9, 11; Venus all houses except 6, 7, 10; Saturn 3, 6, 11; Rahu and Ketu 3, 6, 11.
   Every other house counts as unfavourable. Are the lists right? Is "everything else is unfavourable" right (for example Jupiter in 1 or 6)?
   Should the nodes use the Mars set?
3. **Vedha** (section 3). A favourable transit is cancelled when another graha stands in the paired house; the Sun-Saturn and
   Moon-Mercury pairs never obstruct each other; Rahu and Ketu act as transiting bodies with the Mars table but do not obstruct.
   The pairs are in the matrix. **31 of the 39 pairs are unverified**: only these were seen in any source: Sun 3-9, 6-12,
   10-4, 11-5; Mars 3-12; Mercury 2-5; Moon 1-5; Jupiter 2-12. The rest (including all of Venus and Saturn) came from
   memory of standard textbooks. Please check every pair, the exemptions, and whether vipareeta vedha should be added.
   Is a cancelled house worth 0, or should it be reduced instead (the engine multiplies by 0.0 today)?
4. **Dignity** (section 4). Exaltation, debilitation and own signs per graha, and friend or enemy by the sign lord's natural
   relation. Moolatrikona and compound (panchadha) friendship are not modelled. Adjustments: exalted +0.40, own +0.30,
   friend +0.15, neutral 0, enemy -0.15, debilitated -0.40. Are the tables and the size of the adjustments acceptable?
5. **Aspects** (section 5). Graha Drishti counted in houses: Sun, Moon, Mercury, Venus 7; Mars 4, 7, 8; Jupiter 5, 7, 9;
   Saturn 3, 7, 10; Rahu and Ketu 5, 7, 9. Nature used: Sun, Mars, Saturn, Rahu, Ketu malefic; Mercury, Jupiter, Venus benefic;
   Moon neutral. The aspect only adds a small amount on each category's key houses. Is this acceptable, and are the node aspects right?
6. **Retrograde, combustion, nodes** (section 6). Retrograde multiplies a graha's effect by 0.8 (not a classical rule; keep, change
   or remove?). Combustion halves the effect inside these distances from the Sun: Moon 12, Mars 17, Mercury 14 (12 when
   retrograde), Jupiter 11, Venus 10 (8 when retrograde), Saturn 15 degrees. Drik uses visibility-based limits instead, so the two
   differ near the limit. Which convention should we use, and what should the penalty be?
7. **Category mapping and weights** (section 7). Which grahas matter for love, career, health and money, and how much
   (for example love: Venus 5, Jupiter 3, Moon 2, Mars 2, Rahu-Ketu 2, Saturn 1), and which houses are "key" for each category (love 5 and 7,
   career 6 and 10, health 1 and 6, money 2 and 11). These are our design, not classical. Do they make sense?
8. **Score scale and bands.** Centre 59, scale 45, range 5-95; Supportive 60 and above, Challenging below 40. Calibrated so
   the three bands occur about 20, 55 and 22 percent of the time over a year. Is a 0-100 index and the band wording
   acceptable, or should it be shown differently?
9. **Saturn flags** (section 7, informational only). Sade Sati (Saturn 12, 1, 2 from the Moon), Ashtama (8), Kantaka (4, 7, 10). Not scored. Right houses and names?
10. **Reading text** (section 9). English, Hindi and Gujarati wording for the names, band labels, the category sentences and the
    overall sentences. Check meaning, tone, certainty, and that health and money text stays general.
11. **Candidate additions** (section 10.1). Chandrabala, Tarabala, Moon nakshatra of the day, tithi, Chandrashtama and yogas
    are not in the engine. Which should be added, with what rule? Tarabala needs the person's birth nakshatra, which a
    Moon-sign product does not have.

## 5. Questions we cannot answer ourselves

- Do the favourable houses apply from the Moon alone for a general column, or should they be read together with Sun-sign or lagna?
- Is a combined score (rather than a qualitative reading) a fair way to present Gochar?
- Which texts or schools should the product follow so we can cite them?
- Is there any rule here you would remove entirely?

## 6. Things not to read into the numbers

- Another website's scores were compared with ours only to see how they behave. Agreement with it is not evidence of correctness
  and we did not tune our scores to match it.
- Passing tests only shows the code matches how we wrote the rules.
- Weights and bands are provisional and will change after your review. Each change gets a new ruleset version.

## 7. Files to open

- `docs/RASHIFAL_JYOTISH_VALIDATION_MATRIX.md`: every rule, text for review, hand-derived cases, sign-off table.
- `docs/RASHIFAL_RULEBOOK_SOURCES.md`: where each rule came from and how confident we are.
- `app/rashifal/rules/gochar_v3.json`: the exact numbers the engine uses.

## 8. Decision record

| Reviewer name and role | Tradition or school followed | Date | Overall decision | Required changes |
|---|---|---|---|---|
| | | | | |
