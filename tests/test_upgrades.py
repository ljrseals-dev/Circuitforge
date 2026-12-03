import csv, hashlib, io, json, os, subprocess
import numpy as np
import circuitforge.spice_backend as sb
from circuitforge import Circuit, Cache, FicheIndex, NewsprintIndex
from circuitforge import archives
from circuitforge.cases import DX21_SOURCES
from circuitforge.dossier import build_dossier
from circuitforge.filters import best_e24, min_order, sallen_key_butterworth, snap, snap_e24
from circuitforge.kicad import to_bom_csv, to_kicad_net
from circuitforge.mask import DX21_MASK, check_mask, gains_at, monte_carlo
from circuitforge.patents import extract_figures, index_patent_figures


def test_opamp_sallen_key_is_butterworth():
    c = Circuit.parse(sallen_key_butterworth(2, 10e3))
    assert not c.erc()
    g = gains_at(c, [10e3, 100e3])
    assert abs(g[0] + 3.01) < 0.05 and abs(g[1] + 40.0) < 0.2      # -3 dB at fc, 40 dB/decade


def test_min_order_and_mask():
    n, fc = min_order(20000, 1.0, 27965, 20.0)
    assert n == 10 and 21000 < fc < 22000
    assert check_mask(Circuit.parse(sallen_key_butterworth(n, fc)), DX21_MASK).passed
    rc = Circuit.parse("V1 in 0 AC 1\nR1 in out 1k\nC1 out 0 7.958n")
    assert not check_mask(rc, DX21_MASK).passed                    # single pole cannot do both


def test_e24_snap_and_best_build():
    assert snap(4.8) == 4.7 and snap(9.6) == 10
    n, fc = min_order(20000, 1.0, 27965, 20.0)
    c, slack = best_e24(n, fc, DX21_MASK)
    assert slack > 0 and check_mask(c, DX21_MASK).passed


def test_monte_carlo_is_seeded_and_tolerance_hurts():
    n, fc = min_order(20000, 1.0, 27965, 20.0)
    c = Circuit.parse(sallen_key_butterworth(n, fc))
    a = monte_carlo(c, DX21_MASK, 0.05, 60, 1); b = monte_carlo(c, DX21_MASK, 0.05, 60, 1)
    assert a == b and monte_carlo(c, DX21_MASK, 0.01, 60, 1)["yield"] >= a["yield"]


def test_erc_sees_opamp_pins():
    bad = Circuit.parse("V1 in 0 AC 1\nR1 in b 1k\nE1 out 0 b out 1e6\nC1 zz 0 1n")
    assert any("dangling" in e for e in bad.erc())


def test_kicad_net_and_bom():
    c = Circuit.parse(sallen_key_butterworth(3, 10e3))
    net = to_kicad_net(c)
    assert net.count("(") == net.count(")") and '(ref "E1")' in net and '(name "GND")' in net
    for k in c.components:                                           # every part appears in some net
        assert f'(ref "{k.name}")' in net.split("(nets")[1]
    rows = list(csv.reader(io.StringIO(to_bom_csv(c))))
    assert rows[0][0] == "qty" and any("ideal op-amp" in r[-1] for r in rows)


def test_ngspice_absent_returns_none_and_fake_agrees(monkeypatch):
    c = Circuit.parse("V1 in 0 AC 1\nR1 in out 1k\nC1 out 0 159.15n")
    mask = DX21_MASK
    monkeypatch.setattr(sb.shutil, "which", lambda n: None)
    assert sb.ngspice_check(c, mask) is None
    monkeypatch.setattr(sb.shutil, "which", lambda n: "/fake/ngspice")
    mine = gains_at(c, [l.f_hz for l in mask.limits])
    seq = iter(mine)
    class R: pass
    def fake(*a, **k):
        r = R(); r.stdout = f"vdb(out) = {next(seq):.6f}\n"; return r
    monkeypatch.setattr(sb.subprocess, "run", fake)
    assert sb.ngspice_check(c, mask)["agree"] is True


def test_dossier_files_hashes_and_determinism(tmp_path):
    n, fc = min_order(20000, 1.0, 27965, 20.0)
    c = Circuit.parse(sallen_key_butterworth(n, fc))
    r1 = build_dossier(c, DX21_MASK, DX21_SOURCES, str(tmp_path / "a"), "t", mc_n=20)
    r2 = build_dossier(c, DX21_MASK, DX21_SOURCES, str(tmp_path / "b"), "t", mc_n=20)
    assert r1["manifest"] == r2["manifest"] and r1["passed"]
    for name, h in r1["manifest"]["files"].items():
        assert hashlib.sha256(open(tmp_path / "a" / name, "rb").read()).hexdigest() == h
    rep = open(tmp_path / "a" / "report.md").read()
    assert "needs human review" in rep and "cross-check" in rep


HTML = ('<img src="https://patentimages.storage.googleapis.com/aa/US1-1.png">'
        '<img src="https://patentimages.storage.googleapis.com/bb/US1-2.png">'
        '<p>FIG. 1 is a block diagram of a tone generator.</p><p>FIG. 2 shows a modulation envelope.</p>')


def test_patent_figures_indexed_link_only(tmp_path):
    f = extract_figures(HTML)
    assert len(f["images"]) == 2 and f["paired"]
    cache = Cache(str(tmp_path), fetcher=lambda u: HTML, min_interval=0)
    fi = FicheIndex()
    assert index_patent_figures(cache, "4018121", fi, "Method of synthesizing a musical sound") == 2
    hit = fi.search("modulation envelope")[0]
    assert hit.source.url.endswith("US1-2.png") and hit.meta["license"] == "link-only"


def test_archives_license_filter_and_guards(tmp_path):
    ia = json.dumps({"response": {"docs": [
        {"identifier": "open1", "title": "Radio notes", "date": "1931", "licenseurl": "https://creativecommons.org/publicdomain/mark/1.0/"},
        {"identifier": "closed1", "title": "Locked", "licenseurl": ""}]}})
    def fetch(u):
        if "advancedsearch" in u: return ia
        if u.endswith("_djvu.txt"): return "A simple crystal radio filter."
        if "chronicling" in u or "loc.gov" in u:
            return json.dumps({"results": [{"id": "https://www.loc.gov/item/sn1/1931-01-01/ed-1/", "title": "Daily", "date": "1931-01-01"}]})
        return "OCR text of a 1931 radio column."
    cache = Cache(str(tmp_path), fetcher=fetch, min_interval=0)
    hits = archives.ia_search(cache, "radio")
    assert [h["identifier"] for h in hits] == ["open1"]
    idx = NewsprintIndex(); archives.ia_ingest(cache, idx, hits[0])
    assert idx.search("crystal radio")[0].source.license.startswith("https://creativecommons")
    loc = archives.loc_search(cache, "radio", 1930, 1935)
    archives.loc_ingest(cache, idx, loc[0]); assert idx.search("1931 radio column")
    for bad in (lambda: archives.loc_search(cache, "synth", 1980, 1985),
                lambda: archives.loc_ingest(cache, idx, {"id": "x", "title": "t", "date": "1985-01-01"})):
        try: bad()
        except ValueError: continue
        raise AssertionError("1985 must be refused as public domain")
    assert "Not public domain" in archives.coverage_note(1985)
