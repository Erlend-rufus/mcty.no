"""Stedfortreder for scipy.ndimage. Se LESMEG.txt to mapper opp."""


def __getattr__(navn):
    raise AttributeError("scipy.ndimage.%s er en stedfortreder. Bygg scenen på en maskin med scipy." % navn)
