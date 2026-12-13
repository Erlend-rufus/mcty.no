"""Stedfortreder for scipy.interpolate. Se LESMEG.txt to mapper opp."""


def RegularGridInterpolator(*a, **k):
    raise RuntimeError("scipy.interpolate.RegularGridInterpolator er en stedfortreder. Bygg scenen på en maskin med scipy.")


def RBFInterpolator(*a, **k):
    raise RuntimeError("scipy.interpolate.RBFInterpolator er en stedfortreder. Bygg modellen på en maskin med scipy.")
