"""B. Microfiche: per-page index of archival datasheet / app-note OCR with page-image links."""
from dataclasses import dataclass
from .provenance import Hit, Source
from .textindex import TextIndex


@dataclass
class Page:
    doc_id: str
    page: int
    ocr_text: str
    title: str = ""
    date: str | None = None
    image_url: str | None = None
    doc_url: str | None = None
    license: str | None = None
    note: str = ""


class FicheIndex(TextIndex):
    def add(self, p: Page):
        if not p.license or p.license == "unknown":
            raise ValueError(f"{p.doc_id} p{p.page}: refusing to index without a known open license")
        if not (p.image_url or p.doc_url or p.note):
            raise ValueError(f"{p.doc_id} p{p.page}: need a url or a note")
        self._add(f"{p.doc_id}#p{p.page}", p.__dict__.copy(), p.title + "\n" + p.ocr_text)

    def search(self, q: str, k: int = 5) -> list[Hit]:
        out = []
        for m, snip in self._search(q, k):
            src = Source("microfiche", f"{m['doc_id']}#p{m['page']}",
                         f"{m['title'] or m['doc_id']} (page {m['page']})", m["date"],
                         m["image_url"] or m["doc_url"], m["license"], note=m["note"])
            out.append(Hit(src, snip, m))
        return out
