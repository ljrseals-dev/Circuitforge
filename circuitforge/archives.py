"""Open-archive ingestion (all fetching goes through cache.Cache: UA, robots.txt, 1 req/s).

Reality check on 1985: open newspaper archives are thin. Chronicling America is public domain only through
1963. Internet Archive has openly licensed items (filtered here by licenseurl). 1985 mass-market papers and
trade magazines are copyrighted: link to them (see provenance.Source), don't ingest them.
Response shapes below follow the public APIs from memory and are UNVERIFIED against live responses;
tests use synthetic fixtures. Parsing is defensive and fails loudly.
"""
import json, urllib.parse
from .newsprint import Article, NewsprintIndex

OPEN = ("creativecommons.org", "publicdomain")
LOC_PD_LAST_YEAR = 1963


def coverage_note(year: int) -> str:
    if year <= LOC_PD_LAST_YEAR:
        return "Chronicling America (public domain) can cover this year; also check Internet Archive."
    return ("Not public domain. Only openly licensed Internet Archive items can be ingested; "
            "link to commercial newspapers and magazines instead.")


def ia_search(cache, query: str, rows: int = 10) -> list[dict]:
    q = [("q", query), ("fl[]", "identifier"), ("fl[]", "title"), ("fl[]", "date"), ("fl[]", "licenseurl"),
         ("rows", rows), ("output", "json")]
    data = json.loads(cache.get("https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(q)))
    docs = data["response"]["docs"]
    return [d for d in docs if any(o in str(d.get("licenseurl", "")) for o in OPEN)]


def ia_ingest(cache, index: NewsprintIndex, hit: dict) -> str:
    i = hit["identifier"]
    text = cache.get(f"https://archive.org/download/{i}/{i}_djvu.txt")
    index.add(Article(id=f"ia:{i}", title=hit.get("title", i), text=text, date=str(hit.get("date", ""))[:10] or None,
                      url=f"https://archive.org/details/{i}", license=hit["licenseurl"]))
    return i


def loc_search(cache, query: str, year_from: int, year_to: int, rows: int = 10) -> list[dict]:
    if year_to > LOC_PD_LAST_YEAR:
        raise ValueError(f"Chronicling America is only treated as public domain through {LOC_PD_LAST_YEAR}; "
                         f"{coverage_note(year_to)}")
    url = "https://www.loc.gov/collections/chronicling-america/?" + urllib.parse.urlencode(
        {"q": query, "dates": f"{year_from}/{year_to}", "fo": "json", "c": rows})
    res = json.loads(cache.get(url)).get("results", [])
    return [{"id": r.get("id") or r.get("url"), "title": r.get("title", ""), "date": str(r.get("date", ""))}
            for r in res if r.get("id") or r.get("url")]


def loc_ingest(cache, index: NewsprintIndex, hit: dict) -> str:
    year = int(hit["date"][:4]) if hit.get("date", "")[:4].isdigit() else None
    if year is None or year > LOC_PD_LAST_YEAR:
        raise ValueError(f"{hit.get('id')}: date {hit.get('date')!r} is not verifiably public domain")
    text = cache.get(hit["id"].rstrip("/") + "/ocr.txt")
    index.add(Article(id=f"loc:{hit['id']}", title=hit["title"], text=text, date=hit["date"],
                      url=hit["id"], license="public-domain"))
    return hit["id"]
