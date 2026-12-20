"""refraction.rs: Bennett's and Sæmundsson's formulas, held at the altitudes where they turn (C5)."""
from .coords import deg_to_rad
from .num import tan

BENNETT_MIN_ALT = -1.696298833080845                                    # √7.31 − 4.4
SAEMUNDSSON_MIN_ALT = -1.9006386928237575                                # √10.3 − 5.11
STANDARD_PRESSURE_MBAR = 1010.0


def refraction_bennett(apparent_alt_deg):
    h = BENNETT_MIN_ALT if apparent_alt_deg < BENNETT_MIN_ALT else apparent_alt_deg
    return 1.0 / tan(deg_to_rad(h + 7.31 / (h + 4.4))) / 60.0


def refraction_saemundsson(true_alt_deg):
    h = SAEMUNDSSON_MIN_ALT if true_alt_deg < SAEMUNDSSON_MIN_ALT else true_alt_deg
    return 1.02 / tan(deg_to_rad(h + 10.3 / (h + 5.11))) / 60.0


def apparent_to_true(apparent_alt_deg):
    return apparent_alt_deg - refraction_bennett(apparent_alt_deg)


def true_to_apparent(true_alt_deg):
    return true_alt_deg + refraction_saemundsson(true_alt_deg)


def refraction_with_conditions(alt_deg, pressure_mbar, temp_celsius):
    base = refraction_bennett(alt_deg)
    if pressure_mbar <= 0.0 or temp_celsius <= -273.0:
        return 0.0
    return base * ((pressure_mbar / STANDARD_PRESSURE_MBAR) * (283.0 / (273.0 + temp_celsius)))
