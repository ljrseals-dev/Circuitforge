"""Worked case: Yamaha DX21 (1985). Sources are link-only unless an open license is stated."""
from .provenance import Source

PASS = (20000.0, 1.0)        # droop <= 1 dB at 20 kHz
STOP = (27965.0, 20.0)       # >= 20 dB at Nyquist (YM2164 ~55.93 kHz sample rate / 2)

DX21_SOURCES = [
    Source("patent", "US4018121", "Method of synthesizing a musical sound (Chowning; licensed to Nippon Gakki/Yamaha)",
           "1977", "https://patents.google.com/patent/US4018121A", "unknown",
           note="the FM technique behind the DX series; prior-art reading only"),
    Source("newspaper", "muzines-21-today-9101", "21 Today, Simon Trask, Electronics & Music Maker", "1985-08",
           "https://www.muzines.co.uk/articles/21-today/9101", "unknown",
           note="period trade MAGAZINE (not a newspaper); copyrighted, link only"),
    Source("newspaper", "muzines-dx21-12t", "Yamaha DX21 Synth, Mark Jenkins, One Two Testing", "1985-08",
           "https://www.muzines.co.uk/articles/yamaha-dx21-synth/11837", "unknown",
           note="period trade MAGAZINE; copyrighted, link only"),
    Source("manual", "dx21-chips", "DX21 hardware: Hitachi HD63B03XP CPU, YM2164 (OPP), YM3012 DAC", "1985",
           "https://en.wikipedia.org/wiki/Yamaha_DX21", "CC-BY-SA-4.0"),
    Source("manual", "dx21-reconstruction-filter", "Output filter values on the real board", "1985",
           note="not public; the filter in this dossier is an original design, not Yamaha's", confidence=0.3),
]
