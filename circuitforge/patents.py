"""Patent search (PatentsView API) + local SQLite full-text index you can grow over time.

PatentsView PatentSearch API needs a free key: set PATENTSVIEW_API_KEY.
Figures/sketches: Google Patents pages and USPTO full-text PDFs carry the drawings;
`figure_links()` gives you the URLs to fetch them with your own downloader.
"""
import json, os, sqlite3, urllib.request

API = "https://search.patentsview.org/api/v1/patent/"
FIELDS = ["patent_id", "patent_title", "patent_abstract", "patent_date"]


def search_remote(query: str, limit: int = 25, key: str | None = None) -> list[dict]:
    key = key or os.environ.get("PATENTSVIEW_API_KEY")
    if not key:
        raise RuntimeError("Set PATENTSVIEW_API_KEY (free at patentsview.org).")
    body = {"q": {"_text_all": {"patent_abstract": query}}, "f": FIELDS,
            "o": {"size": limit}, "s": [{"patent_date": "desc"}]}
    req = urllib.request.Request(API, json.dumps(body).encode(),
                                 {"X-Api-Key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("patents", [])


def figure_links(patent_id: str) -> dict:
    pid = str(patent_id)
    return {"google_patents": f"https://patents.google.com/patent/US{pid}",
            "uspto_pdf": f"https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/{pid}"}


class PatentDB:
    def __init__(self, path="patents.db"):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS p USING fts5("
                        "patent_id UNINDEXED, patent_title, patent_abstract, patent_date UNINDEXED)")

    def add(self, rows: list[dict]):
        self.db.executemany("INSERT INTO p VALUES (?,?,?,?)",
                            [(r.get("patent_id"), r.get("patent_title"),
                              r.get("patent_abstract"), r.get("patent_date")) for r in rows])
        self.db.commit()

    def search(self, q: str, limit: int = 10):
        cur = self.db.execute("SELECT patent_id, patent_title, patent_date FROM p "
                              "WHERE p MATCH ? ORDER BY rank LIMIT ?", (q, limit))
        return [dict(zip(("patent_id", "patent_title", "patent_date"), r)) for r in cur]
