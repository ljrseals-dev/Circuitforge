"""SQLite FTS5 wrapper shared by the newsprint and microfiche indexes."""
import json, re, sqlite3


def fts_query(q: str) -> str:
    words = re.findall(r"\w+", q.lower())
    return " OR ".join(f'"{w}"' for w in words)


class TextIndex:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS t USING fts5(key UNINDEXED, meta UNINDEXED, body)")

    def _add(self, key: str, meta: dict, body: str):
        self.db.execute("INSERT INTO t VALUES (?,?,?)", (key, json.dumps(meta), body))
        self.db.commit()

    def _search(self, q: str, k: int):
        m = fts_query(q)
        if not m:
            return []
        cur = self.db.execute("SELECT meta, snippet(t, 2, '[', ']', '…', 14) FROM t "
                              "WHERE t MATCH ? ORDER BY rank LIMIT ?", (m, k))
        return [(json.loads(a), b) for a, b in cur]
