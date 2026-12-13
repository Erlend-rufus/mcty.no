"""Stedfortreder for PIL.Image. Se LESMEG.txt to mapper opp."""


def __getattr__(navn):
    raise AttributeError("PIL.Image.%s er en stedfortreder. Bruk en maskin med Pillow." % navn)
