"""A. Newsprint: index historical electronics articles; heuristically extract circuits."""
import re
from dataclasses import dataclass, field
from .netlist import Circuit
from .provenance import Hit, Source
from .textindex import TextIndex


@dataclass
class Article:
    id: str
    title: str
    text: str
    date: str | None = None
    url: str | None = None
    license: str | None = None      # required: public-domain / openly licensed only
    note: str = ""


class NewsprintIndex(TextIndex):
    def add(self, a: Article):
        if not a.license or a.license == "unknown":
            raise ValueError(f"{a.id}: refusing to index an article without a known open license")
        if not a.url and not a.note:
            raise ValueError(f"{a.id}: need a url or a note")
        self._add(a.id, a.__dict__.copy(), a.title + "\n" + a.text)

    def ingest_url(self, cache, url, title, date=None, license=None):
        """Fetch (via Cache) already-OCR'd plain text of an open archive page and index it."""
        self.add(Article(id=url, title=title, text=cache.get(url), date=date, url=url, license=license))

    def search(self, q: str, k: int = 5) -> list[Hit]:
        out = []
        for m, snip in self._search(q, k):
            src = Source("newspaper", m["id"], m["title"], m["date"], m["url"], m["license"],
                         note=m["note"])
            out.append(Hit(src, snip, m))
        return out


@dataclass
class Extracted:
    circuit: Circuit
    confidence: float
    evidence: list = field(default_factory=list)   # (start, end, text) spans in the source text
    method: str = ""

    @property
    def needs_review(self) -> bool:
        return self.confidence < 0.8


_R = re.compile(r"(\d*\.?\d+)\s*-?\s*(k|meg)?\s*-?\s*(?:ohms?|Ω)(?!\w)", re.I)
_C = re.compile(r"(\d*\.?\d+)\s*-?\s*(µf|uf|mfd|nf|pf)(?!\w)", re.I)
_CS = {"µf": 1e-6, "uf": 1e-6, "mfd": 1e-6, "nf": 1e-9, "pf": 1e-12}   # 'mfd' = microfarads in old print
_RS = {None: 1.0, "k": 1e3, "meg": 1e6}
_LINE = re.compile(r"^[ \t]*[RCLV]\d+[ \t]+\S+[ \t]+\S+[ \t]+\S.*$", re.M)
_LOW = re.compile(r"low[- ]?pass|integrat|filter|roll[- ]?off|smooth", re.I)
_HIGH = re.compile(r"high[- ]?pass|differentiat|coupling|blocking", re.I)


def extract_circuits(text: str) -> list[Extracted]:
    """Explicit netlist lines (0.95), else a single R+C prose guess (<=0.65, always needs review)."""
    out = []
    lines = list(_LINE.finditer(text))
    if lines:
        try:
            c = Circuit.parse("\n".join(m.group(0) for m in lines))
            if not c.erc():
                out.append(Extracted(c, 0.95, [(m.start(), m.end(), m.group(0).strip()) for m in lines],
                                     "netlist-lines"))
        except ValueError:
            pass
    r, c_ = _R.search(text), _C.search(text)
    if r and c_ and not out:
        rv = float(r.group(1)) * _RS[(r.group(2) or "").lower() or None]
        cv = float(c_.group(1)) * _CS[c_.group(2).lower()]
        high = bool(_HIGH.search(text)) and not _LOW.search(text)
        body = ("C1 in out {c:.6g}\nR1 out 0 {r:.6g}" if high else
                "R1 in out {r:.6g}\nC1 out 0 {c:.6g}").format(r=rv, c=cv)
        circ = Circuit.parse("V1 in 0 AC 1\n" + body)
        conf = 0.4 + (0.15 if (_HIGH if high else _LOW).search(text) else 0.0)
        conf += 0.1 if len(_R.findall(text)) == 1 and len(_C.findall(text)) == 1 else 0.0
        out.append(Extracted(circ, min(conf, 0.65),
                             [(r.start(), r.end(), r.group(0)), (c_.start(), c_.end(), c_.group(0))],
                             "prose-rc-guess"))
    return out
