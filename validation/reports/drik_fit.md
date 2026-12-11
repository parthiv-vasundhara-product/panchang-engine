# drik-v1 offset fit (calibration/holdout)

Calibration fit (arcsec): ayanamsha offset A = +23.6, Moon offset M = -16.0
Shipped drik-v1: A = +24.4, M = -20.0

Residual = engine - Drik end time (Drik displays truncated minutes: expected centre ~ +30 s).

## baseline (no offsets, no nutation)
```
calibration  n=24 median= +35.0s mean= +28.9s min=  -48s max=  +86s
holdout      n=19 median= +45.0s mean= +34.7s min=  -54s max=  +99s
```
## fitted on calibration only
```
calibration  n=24 median= +28.3s mean= +29.7s min=   +5s max=  +66s
holdout      n=19 median= +35.4s mean= +34.9s min=   +4s max=  +65s
```
## shipped drik-v1
```
calibration  n=24 median= +21.9s mean= +23.2s min=   +0s max=  +63s
holdout      n=19 median= +27.1s mean= +28.4s min=   -1s max=  +56s
```

## Per-event residuals, shipped drik-v1
```
calibration delhi      2025-01-14 tithi          +2s
calibration delhi      2025-01-14 karana        +19s
calibration delhi      2025-01-14 nakshatra      +6s
calibration delhi      2025-01-14 yoga           +1s
holdout     ahmedabad  2025-03-14 tithi         +56s
holdout     ahmedabad  2025-03-14 karana        +56s
holdout     ahmedabad  2025-03-14 yoga          +18s
calibration bengaluru  2025-04-12 tithi         +31s
calibration bengaluru  2025-04-12 karana        +41s
calibration bengaluru  2025-04-12 nakshatra      +0s
calibration bengaluru  2025-04-12 yoga           +6s
holdout     mumbai     2025-08-16 tithi         +27s
holdout     mumbai     2025-08-16 karana        +38s
holdout     mumbai     2025-08-16 nakshatra     +52s
holdout     mumbai     2025-08-16 yoga          +47s
calibration guwahati   2025-10-10 tithi         +27s
calibration guwahati   2025-10-10 karana        +19s
calibration guwahati   2025-10-10 nakshatra     +27s
calibration guwahati   2025-10-10 yoga          +63s
holdout     ahmedabad  2025-10-21 tithi         +27s
holdout     ahmedabad  2025-10-21 karana        +27s
holdout     ahmedabad  2025-10-21 nakshatra      -1s
holdout     ahmedabad  2025-10-21 yoga           -1s
calibration kolkata    2026-02-15 tithi         +40s
calibration kolkata    2026-02-15 karana        +40s
calibration kolkata    2026-02-15 nakshatra     +23s
calibration kolkata    2026-02-15 yoga          +21s
holdout     delhi      2026-03-03 tithi         +15s
holdout     delhi      2026-03-03 karana        +15s
holdout     delhi      2026-03-03 nakshatra     +37s
holdout     delhi      2026-03-03 yoga           +2s
calibration chennai    2026-12-09 tithi          +7s
calibration chennai    2026-12-09 karana         +7s
calibration chennai    2026-12-09 nakshatra     +37s
calibration chennai    2026-12-09 yoga          +18s
holdout     ahmedabad  2030-06-17 tithi         +10s
holdout     ahmedabad  2030-06-17 karana        +41s
holdout     ahmedabad  2030-06-17 nakshatra     +46s
holdout     ahmedabad  2030-06-17 yoga          +29s
calibration ahmedabad  2030-11-02 tithi         +31s
calibration ahmedabad  2030-11-02 karana        +23s
calibration ahmedabad  2030-11-02 nakshatra      +8s
calibration ahmedabad  2030-11-02 yoga          +60s
```