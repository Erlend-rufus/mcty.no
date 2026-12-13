"""Stedfortreder for matplotlib.path. Se LESMEG.txt to mapper opp."""


def Path(*a, **k):
    raise RuntimeError("matplotlib.path.Path er en stedfortreder. Bygg modellen på en maskin med matplotlib.")
