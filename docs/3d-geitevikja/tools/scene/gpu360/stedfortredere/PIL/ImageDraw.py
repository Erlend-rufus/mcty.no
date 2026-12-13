"""Stedfortreder for PIL.ImageDraw. Se LESMEG.txt to mapper opp."""


def __getattr__(navn):
    raise AttributeError("PIL.ImageDraw.%s er en stedfortreder. Bruk en maskin med Pillow." % navn)
