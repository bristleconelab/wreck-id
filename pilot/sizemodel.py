"""Shared size-model pieces for stage 2 (q3b.py, expert_rank.py)."""
import math

import numpy as np


def norm(x, m, s):
    return np.exp(-0.5 * ((x - m) / s) ** 2) / (s * math.sqrt(2 * math.pi))


def fit_mixture(x, iters=500):
    """Two Gaussians on ln(sonar/registered): core (mean free, small sd) + tail (wide), by EM."""
    x = np.asarray(x)
    w, m1, s1, m2, s2 = 0.8, 0.0, 0.08, -0.2, 0.4
    for _ in range(iters):
        p1 = w * norm(x, m1, s1)
        p2 = (1 - w) * norm(x, m2, s2)
        r = p1 / (p1 + p2)
        w = r.mean()
        m1 = (r * x).sum() / r.sum()
        s1 = max(math.sqrt((r * (x - m1) ** 2).sum() / r.sum()), 0.03)
        m2 = ((1 - r) * x).sum() / (1 - r).sum()
        s2 = max(math.sqrt(((1 - r) * (x - m2) ** 2).sum() / (1 - r).sum()), 0.15)
    return dict(w=float(w), m1=float(m1), s1=float(s1), m2=float(m2), s2=float(s2), n=len(x))
