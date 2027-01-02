"""The uneven gravity of the Earth once more, written out term by term, for the tests of `gravity.py` and
`integrated.py`.

Nothing here is taken from the package: the coefficients are those of another field, JGM-3, and Legendre's
functions stand here as the textbooks print them."""

import numpy as np

MU_m3_s2, RADIUS_m = 3.986004415e14, 6378136.3
"""Those of JGM-3."""

JGM3 = {
    (2, 0): (-4.84169548456e-4, 0.0),
    (2, 1): (-1.8698764e-10, 1.19528010e-9),
    (2, 2): (2.43926074866e-6, -1.40026639759e-6),
    (3, 0): (9.57170590888e-7, 0.0),
    (3, 1): (2.03013720555e-6, 2.48130798256e-7),
    (3, 2): (9.04706341273e-7, -6.18922846478e-7),
    (3, 3): (7.21144939823e-7, 1.41420398474e-6),
    (4, 0): (5.39777068357e-7, 0.0),
    (4, 1): (-5.36243554299e-7, -4.73772370616e-7),
    (4, 2): (3.50670156459e-7, 6.62571345943e-7),
    (4, 3): (9.90868905774e-7, -2.00987354847e-7),
    (4, 4): (-1.88481367425e-7, 3.08848036904e-7),
}
"""Normalised C and S by (degree, order): the field JGM-3 (Tapley and others, Journal of Geophysical Research
101, 1996, 28029), copied from the ICGEM file `JGM3` that the Python package `brahe` 1.10.0 carries. EGM96
was made later and from more data; down to degree 4 they are within one part in a thousand of each other."""

SQUARED_FACTORS = {
    **{(2, 0): 5, (2, 1): 5 / 3, (2, 2): 5 / 12},
    **{(3, 0): 7, (3, 1): 7 / 6, (3, 2): 7 / 60, (3, 3): 7 / 360},
    **{(4, 0): 9, (4, 1): 9 / 10, (4, 2): 1 / 20, (4, 3): 1 / 280, (4, 4): 1 / 2240},
}
"""With the square root of its factor, each harmonic has a mean square of 1 over the sphere: that is what
"normalised" means."""


def uneven_potential_m2_s2(positions_m: np.ndarray, terms: tuple[tuple[int, int], ...]) -> np.ndarray:
    """Return what these terms of JGM-3 add to the potential at Earth-fixed positions `[..., xyz]`."""
    x, y, z = np.moveaxis(positions_m, -1, 0)
    distance_m = np.linalg.norm(positions_m, axis=-1)
    s, longitude = z / distance_m, np.arctan2(y, x)
    c = np.sqrt(1 - s * s)
    legendre = {
        (2, 0): (3 * s**2 - 1) / 2,
        (2, 1): 3 * s * c,
        (2, 2): 3 * c**2,
        (3, 0): (5 * s**3 - 3 * s) / 2,
        (3, 1): 3 / 2 * c * (5 * s**2 - 1),
        (3, 2): 15 * s * c**2,
        (3, 3): 15 * c**3,
        (4, 0): (35 * s**4 - 30 * s**2 + 3) / 8,
        (4, 1): 5 / 2 * c * (7 * s**3 - 3 * s),
        (4, 2): 15 / 2 * c**2 * (7 * s**2 - 1),
        (4, 3): 105 * s * c**3,
        (4, 4): 105 * c**4,
    }
    total = np.zeros_like(distance_m)
    for n, m in terms:
        cosine, sine = JGM3[n, m]
        wave = cosine * np.cos(m * longitude) + sine * np.sin(m * longitude)
        total += (RADIUS_m / distance_m) ** n * SQUARED_FACTORS[n, m] ** 0.5 * legendre[n, m] * wave
    return MU_m3_s2 / distance_m * total
