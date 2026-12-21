"""aspect.rs: the five aspects, their orbs and strengths."""
from .coords import normalize_degrees
from .num import abs_, total_key

ANGLE = {"Conjunction": 0.0, "Sextile": 60.0, "Square": 90.0, "Trine": 120.0, "Opposition": 180.0}
ORB = {"Conjunction": 10.0, "Opposition": 10.0, "Trine": 8.0, "Square": 8.0, "Sextile": 6.0}
DEFAULT = [(k, ORB[k]) for k in ANGLE]


def angular_separation(lon1, lon2):
    """Of the difference's size: a negative one turned into the circle loses the digits of a small separation (A18)."""
    diff = normalize_degrees(abs_(lon1 - lon2))
    return 360.0 - diff if diff > 180.0 else diff


def aspect_strength(orb, max_orb):
    return 1.0 - orb / max_orb if max_orb > 0.0 else 1.0


def find_aspect_with_orbs(lon1, lon2, orbs):
    sep, best = angular_separation(lon1, lon2), None
    for kind, max_orb in orbs:
        orb = abs_(sep - ANGLE[kind])
        if orb <= max_orb:
            strength = aspect_strength(orb, max_orb)
            if best is None or strength > best[3]:
                best = kind, sep, orb, strength
    return best


def find_aspect(lon1, lon2):
    return find_aspect_with_orbs(lon1, lon2, DEFAULT)


def find_all_aspects_with_orbs(lon1, lon2, orbs):
    sep, out = angular_separation(lon1, lon2), []
    for kind, max_orb in orbs:
        orb = abs_(sep - ANGLE[kind])
        if orb <= max_orb:
            out.append((kind, sep, orb, aspect_strength(orb, max_orb)))
    return sorted(out, key=lambda a: -total_key(a[3]))                    # stable, as Rust's sort_by


def find_all_aspects(lon1, lon2):
    return find_all_aspects_with_orbs(lon1, lon2, DEFAULT)
