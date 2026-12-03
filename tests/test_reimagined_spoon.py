import contextlib, io, json, os, urllib.request
import circuitforge.cache as cache_mod
from circuitforge import (Cache, Source, Spec, score, parse_dialect, BUILTIN_KITS, NewsprintIndex,
                          Article, FicheIndex, Page, extract_circuits, ReimaginedSpoon, USER_AGENT)
from circuitforge.cli import main
from circuitforge.demo_data import load_demo

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def _no_network(*a, **k):
    raise AssertionError("network used in a test")


def test_source_needs_url_or_note():
    Source("toy", "x", "t", note="hand made")
    try:
        Source("toy", "x", "t")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_cache_hits_disk_and_never_touches_network(tmp_path, monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    calls = []
    c = Cache(str(tmp_path), fetcher=lambda u: calls.append(u) or open(os.path.join(FIX, "article.txt")).read(),
              min_interval=0)
    assert c.get("https://example.org/a") == c.get("https://example.org/a")
    assert len(calls) == 1
    assert USER_AGENT.startswith("reimagined-spoon/0.1 (+https://github.com/Ljrseals-dev/reimagined-spoon)")


def test_cache_rate_limits(tmp_path, monkeypatch):
    slept = []
    monkeypatch.setattr(cache_mod.time, "sleep", slept.append)
    monkeypatch.setattr(cache_mod.time, "monotonic", lambda: 100.0)
    c = Cache(str(tmp_path), fetcher=lambda u: "x", min_interval=1.0)
    c.get("https://example.org/1"); c.get("https://example.org/2")
    assert slept and slept[0] == 1.0


def test_newsprint_ingest_via_cache_and_extract(tmp_path):
    c = Cache(str(tmp_path), fetcher=lambda u: open(os.path.join(FIX, "article.txt")).read(), min_interval=0)
    idx = NewsprintIndex()
    idx.ingest_url(c, "https://example.org/a", "Filter note", "1954", "CC0-1.0")
    hit = idx.search("low-pass filter")[0]
    ex = extract_circuits(hit.meta["text"])[0]
    assert ex.needs_review and ex.confidence < 0.8 and ex.evidence
    assert score(ex.circuit.to_spice(), Spec("lowpass", 1000)).total > 0.9


def test_newsprint_refuses_unlicensed():
    try:
        NewsprintIndex().add(Article("a", "t", "x", url="http://x"))
    except ValueError:
        return
    raise AssertionError


def test_explicit_netlist_is_high_confidence():
    ex = extract_circuits("intro\nV1 in 0 AC 1\nR1 in out 1k\nC1 out 0 159n\nend")[0]
    assert ex.confidence >= 0.8 and not ex.needs_review and ex.method == "netlist-lines"


def test_microfiche_search_is_per_page():
    f = FicheIndex()
    f.add(Page("doc", 1, "cover page", license="CC0-1.0", note="demo"))
    f.add(Page("doc", 2, "cutoff frequency of the filter", license="CC0-1.0", image_url="http://x/p2.png"))
    hits = f.search("cutoff")
    assert [h.source.id for h in hits] == ["doc#p2"] and hits[0].source.url == "http://x/p2.png"


def test_toy_dialect_roundtrip_and_instructions():
    kit = BUILTIN_KITS[0]
    assert score(kit.to_circuit().to_spice(), Spec("lowpass", 1000)).total > 0.9
    steps = kit.build_instructions()
    assert steps[0].startswith("Step 1: Connect spring A to ") and any("ground rail" in s for s in steps)


def test_toy_dialect_rejects_bad_pin():
    try:
        parse_dialect("part R1 R 1k\nconnect R1.1 R9.1")
    except ValueError:
        return
    raise AssertionError


def test_scoop_every_source_cited_and_review_flagged():
    sc = load_demo().scoop("low-pass filter")
    assert sc.sources and all(s.url or s.note for s in sc.sources)
    assert any(s.needs_review for s in sc.seeds) and any(not s.needs_review for s in sc.seeds)
    d = json.loads(sc.to_json())
    assert d["sources"] and d["seeds"]


def test_design_receives_prior_art():
    prompts = []
    good = "```spice\nV1 in 0 AC 1\nR1 in out 1k\nC1 out 0 159.15n\n```"
    net, res, sc = load_demo().design(Spec("lowpass", 1000), lambda p: prompts.append(p) or good)
    assert res.total > 0.95 and "Prior art found" in prompts[0]


def test_cli_spoon_json_and_alias():
    for name in ("spoon", "reimagined-spoon"):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            main([name, "low-pass filter", "--demo", "--json"])
        assert json.loads(buf.getvalue())["sources"]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        main(["spoon", "low-pass filter", "--demo"])
    assert "needs human review" in buf.getvalue()
