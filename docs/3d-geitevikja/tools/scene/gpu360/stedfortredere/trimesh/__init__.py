"""Stedfortreder for trimesh på den leide maskinen. Se LESMEG.txt i mappa over."""


def __getattr__(navn):
    raise AttributeError("trimesh.%s er en stedfortreder. Bygg modellen på en maskin med trimesh." % navn)
