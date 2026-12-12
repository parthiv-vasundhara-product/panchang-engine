# Rashifal (Gochar) rulebook: sources, confidence and what the engine does

Ruleset `gochar-experimental-3.0.0` (`app/rashifal/rules/gochar_v3.json`). Research date 2026-12-12.
**Limit of this research:** only secondary web sources could be read. No primary verse text (Brihat Parashara Hora Shastra,
Phaladeepika, Jataka Parijata, Saravali) was opened, so nothing here is certified as classical-correct. Every rule below still
needs a qualified Jyotish reviewer to confirm it against a cited verse. A primary text exists to check against: the R. Santhanam
English translation of BPHS on archive.org (`archive.org/download/BPHSEnglish/`), and Phaladeepika translations.

## Classical gochar (Moon-sign transit) rules
| Rule | Engine v3 | Confidence |
|---|---|---|
| Favourable houses from natal Moon: Sun 3,6,10,11; Moon 1,3,6,7,10,11; Mars 3,6,11; Mercury 2,4,6,8,10,11; Jupiter 2,5,7,9,11; Saturn 3,6,11 | Used as is | Agreement across onlinejyotish.com, jagannathhora.com, dekhopanchang.com, theeyeofvedas.blogspot.com (attributed there to Jataka Sara Dipa) |
| Venus favourable in all houses except 6, 7, 10 (=1,2,3,4,5,8,9,11,12) | Used | One source states it as an exception list; matches the commonly quoted Venus list |
| Rahu/Ketu favourable 3,6,11 (Mars-like); bad 5,7,8,12 | Nodes use 3,6,11 | Two sources; others say nodes were treated case by case |
| Jupiter bad 3,4,8,10,12; houses 1 and 6 are in neither list | Houses 1 and 6 count as unfavourable (zero-mean scheme) | Single source for the bad list; treatment of 1 and 6 is my modelling choice |
| Vedha: a favourable transit is cancelled by a graha in the paired house. Pairs: Sun 3-9, 6-12, 10-4, 11-5; Moon 1-5, 3-9, 6-12, 7-2, 10-4, 11-8; Mars 3-12, 6-9, 11-5; Mercury 2-5, 4-3, 6-9, 8-1, 10-8, 11-12; Jupiter 2-12, 5-4, 7-3, 9-10, 11-8; Venus 1-8, 2-7, 3-1, 4-10, 5-9, 8-5, 9-11, 11-6, 12-3; Saturn 3-12, 6-9, 11-5; nodes as Mars | Implemented (v3), factor 0.0 | Principle and the Sun, Mars 3-12, Mercury 2-5, Moon 1-5 and Jupiter 2-12 entries seen in secondary sources; the remaining pairs are from standard textbooks and **not verified by me** |
| Sun-Saturn and Moon-Mercury do not obstruct each other | Implemented | Several sources agree |
| Vipareeta vedha (unfavourable house relieved) | Not modelled | Mentioned in the literature; no source read |
| Sade Sati (Saturn 12,1,2), Ashtama Shani (8), Ardhashtama/Kantaka (4) | Informational flags only, not in scores | Sources agree on the houses; effect strength is interpretation |
| Murthi (Moon's house when a graha changes sign: gold 1,6,11 / silver 2,5,9 / copper 3,7,10 / iron 4,8,12) | Not modelled | One source (Jataka Sara Dipa commentary) |
| Ashtakavarga transit scoring (bindus per sign, 4/5 thresholds, SAV 28 average) | Not modelled | Needs a natal birth chart; the product is Moon-sign based. Sources use differing thresholds |

## Not classical gochar (experimental additions, kept and labelled)
Dignity adjustment, retrograde attenuation, combustion factor (classical orbs; Drik uses visibility-based asta limits), the
graha-drishti aspect term, category weights (love/career/health/money), score scale and band cutoffs (59 centre, 60/40 bands,
calibrated so each band occurs roughly 20/55/22 % over a 2026 sweep). The four life-area scores themselves are not defined by
the classical sources, which describe planet-by-house effects only.

## Dasha and personalisation
Classical practice weighs transits against the native's dasha and natal chart. A Moon-sign daily Rashifal ignores both, so it can
only be a generic indication.

## Sources read (secondary)
onlinejyotish.com/free-astrology/astrology-lessons/lesson_102.php; jagannathhora.com/gochara/; dekhopanchang.com/learn/gochar;
theeyeofvedas.blogspot.com/2025/11/chapter-44-gochara-phala-adhyaya.html; blog.indianastrologysoftware.com/?p=210;
jagannathhora.com/ashtakavarga-explained/. Not read: primary Sanskrit texts or the BPHS PDF.
