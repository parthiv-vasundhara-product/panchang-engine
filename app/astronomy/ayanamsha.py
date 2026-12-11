"""Lahiri (Chitrapaksha) ayanamsha, implemented without Swiss Ephemeris.

Definition used (same reference epoch as the Indian Calendar Reform Committee
value, as commonly implemented):

    mean Lahiri ayanamsha = 23.245524743 deg at JD 2435553.5 (1956-03-21 00:00 TT)
    + accumulated general precession in longitude since that epoch

Accumulated precession uses the IAU 2006 (P03) polynomial.  The "true"
ayanamsha additionally adds nutation in longitude, so that

    sidereal = true_tropical_longitude - true_ayanamsha
             = mean_tropical_longitude - mean_ayanamsha

which is the default convention of most Panchang software.
"""

from __future__ import annotations

import numpy as np

LAHIRI_EPOCH_JD_TT = 2435553.5
LAHIRI_EPOCH_VALUE_DEG = 23.245524743
J2000_JD_TT = 2451545.0


def _precession_longitude_arcsec(t_centuries):
    """General precession in longitude p_A (arcsec) since J2000, IAU 2006."""
    t = t_centuries
    return (
        5028.796195 * t
        + 1.1054348 * t**2
        + 0.00007964 * t**3
        - 0.000023857 * t**4
        - 0.0000000383 * t**5
    )


def lahiri_mean_ayanamsha_deg(jd_tt):
    """Mean Lahiri ayanamsha (degrees) for Julian date(s) in TT."""
    jd_tt = np.asarray(jd_tt, dtype=float)
    t = (jd_tt - J2000_JD_TT) / 36525.0
    t0 = (LAHIRI_EPOCH_JD_TT - J2000_JD_TT) / 36525.0
    delta = _precession_longitude_arcsec(t) - _precession_longitude_arcsec(t0)
    return LAHIRI_EPOCH_VALUE_DEG + delta / 3600.0
