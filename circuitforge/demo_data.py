"""Small SYNTHETIC demo fixtures so `spoon --demo` works offline. Not real archive content."""
from .microfiche import FicheIndex, Page
from .newsprint import Article, NewsprintIndex
from .reimagined_spoon import ReimaginedSpoon

NOTE = "synthetic demo fixture written for this repo; not a real archive item"


def load_demo() -> ReimaginedSpoon:
    news, fiche = NewsprintIndex(), FicheIndex()
    news.add(Article("demo-news-1", "Build a simple tone filter", date="1954", license="CC0-1.0", note=NOTE,
        text="For smoother audio, place a 1 k ohm resistor in series with the input and a 0.16 mfd "
             "capacitor to ground. This low-pass filter rolls off the treble."))
    news.add(Article("demo-news-2", "Crystal set notes", date="1952", license="CC0-1.0", note=NOTE,
        text="V1 in 0 AC 1\nR1 in out 10k\nC1 out 0 15.9n\nA tidy low-pass filter for the detector output."))
    fiche.add(Page("demo-appnote-7", 3, "RC low-pass filter: cutoff frequency f = 1/(2 pi R C).",
        title="Demo application note", date="1971", license="CC0-1.0", note=NOTE))
    return ReimaginedSpoon(newsprint=news, microfiche=fiche)
