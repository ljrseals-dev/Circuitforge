import argparse, sys
from .netlist import Circuit
from .reward import Spec, score


def _spoon(a):
    import os
    from .reimagined_spoon import ReimaginedSpoon
    if a.demo:
        from .demo_data import load_demo
        rs = load_demo()
    else:
        from .newsprint import NewsprintIndex
        from .microfiche import FicheIndex
        from .patents import PatentDB
        d, kw = a.data, {}
        if d:
            for key, cls, fn in (("newsprint", NewsprintIndex, "newsprint.db"),
                                 ("microfiche", FicheIndex, "fiche.db"), ("patents", PatentDB, "patents.db")):
                if os.path.exists(os.path.join(d, fn)):
                    kw[key] = cls(os.path.join(d, fn))
        rs = ReimaginedSpoon(**kw)
    sc = rs.scoop(a.query, a.k)
    if a.json:
        print(sc.to_json()); return
    for s in sc.sources:
        flag = "  ** needs human review **" if s.needs_review else ""
        print(f"[{s.kind}] {s.title} ({s.date or 'n.d.'}) license={s.license} :: {s.url or s.note}{flag}")
    for sd in sc.seeds:
        flag = "  ** needs human review **" if sd.needs_review else ""
        print(f"\nseed from {sd.source.title} (confidence {sd.confidence:.2f}){flag}\n{sd.netlist}")
    if not sc.hits:
        print("nothing scooped (try --demo, or --data DIR)")


def _dossier(a):
    from .cases import DX21_SOURCES
    from .dossier import build_dossier
    from .filters import best_e24, min_order, sallen_key_butterworth
    from .mask import DX21_MASK
    ph, pd_ = (float(x) for x in a.pass_.split(","))
    sh, sd = (float(x) for x in a.stop.split(","))
    n, fc = min_order(ph, pd_, sh, sd)
    if a.e24:
        c, slack = best_e24(n, fc, DX21_MASK)
        print(f"best E24 build slack {slack:.2f} dB" + ("" if slack >= 0 else "  ** no E24 build passes **"))
    else:
        c = Circuit.parse(sallen_key_butterworth(n, fc))
    r = build_dossier(c, DX21_MASK, DX21_SOURCES, a.out, f"DX21 output filter (order {n})", a.tol, a.mc)
    print(f"order {n}, corner {fc:.0f} Hz, mask {'PASS' if r['passed'] else 'FAIL'}; wrote {a.out}")
    for t, m in r["montecarlo"].items():
        print(f"  yield at +/-{float(t)*100:g}%: {m['yield']*100:.0f}%")
    if r["ngspice"] is None:
        print("  ngspice not found: cross-check skipped")


def _archive(a):
    import json
    from . import archives
    from .cache import Cache
    from .newsprint import NewsprintIndex
    cache = Cache(a.cache)
    hits = (archives.ia_search(cache, a.query) if a.source == "ia"
            else archives.loc_search(cache, a.query, a.y0, a.y1))
    for h in hits:
        print(json.dumps(h))
    if a.db:
        idx = NewsprintIndex(a.db)
        ing = archives.ia_ingest if a.source == "ia" else archives.loc_ingest
        print(f"ingested {len([ing(cache, idx, h) for h in hits])} item(s) into {a.db}")


def main(argv=None):
    p = argparse.ArgumentParser("circuitforge")
    s = p.add_subparsers(dest="cmd", required=True)
    e = s.add_parser("eval", help="score a netlist file")
    e.add_argument("file"); e.add_argument("--kind", default="lowpass")
    e.add_argument("--hz", type=float, required=True); e.add_argument("--out", default="out")
    x = s.add_parser("export", help="netlist -> spice|dot|skidl")
    x.add_argument("file"); x.add_argument("fmt", choices=["spice", "dot", "skidl", "kicad", "bom"])
    d = s.add_parser("design", help="LLM design loop (needs ANTHROPIC_API_KEY)")
    d.add_argument("--kind", default="lowpass"); d.add_argument("--hz", type=float, required=True)
    d.add_argument("--model", default="claude-sonnet-5-5")
    q = s.add_parser("patents", help="search patents (needs PATENTSVIEW_API_KEY)")
    q.add_argument("query"); q.add_argument("--db", default="patents.db"); q.add_argument("--n", type=int, default=15)
    sp = s.add_parser("spoon", aliases=["reimagined-spoon"], help="scoop cited prior art + seed netlists")
    sp.add_argument("query"); sp.add_argument("--json", action="store_true")
    sp.add_argument("--demo", action="store_true", help="use bundled synthetic fixtures")
    sp.add_argument("--data", help="dir with newsprint.db / fiche.db / patents.db")
    sp.add_argument("--k", type=int, default=5)
    ds = s.add_parser("dossier", help="design a filter to a mask and write a reproducible dossier")
    ds.add_argument("--out", required=True); ds.add_argument("--pass", dest="pass_", default="20000,1")
    ds.add_argument("--stop", default="27965,20"); ds.add_argument("--tol", type=float, default=0.05)
    ds.add_argument("--mc", type=int, default=300); ds.add_argument("--e24", action="store_true")
    ar = s.add_parser("archive", help="search open archives (ia | loc); optionally ingest to a db")
    ar.add_argument("source", choices=["ia", "loc"]); ar.add_argument("query")
    ar.add_argument("--from", dest="y0", type=int, default=1900); ar.add_argument("--to", dest="y1", type=int, default=1963)
    ar.add_argument("--db"); ar.add_argument("--cache", default=".cache/circuitforge")
    a = p.parse_args(argv)

    if a.cmd == "eval":
        r = score(open(a.file).read(), Spec(a.kind, a.hz, a.out))
        print(f"reward {r.total:.2f}"); [print(" -", n) for n in r.notes]
    elif a.cmd == "export":
        c = Circuit.parse(open(a.file).read())
        from .kicad import to_bom_csv, to_kicad_net
        print({"spice": c.to_spice, "dot": c.to_dot, "skidl": c.to_skidl,
               "kicad": lambda: to_kicad_net(c), "bom": lambda: to_bom_csv(c)}[a.fmt]())
    elif a.cmd == "dossier":
        _dossier(a)
    elif a.cmd == "archive":
        _archive(a)
    elif a.cmd == "design":
        from .agent import design, make_llm
        net, r = design(Spec(a.kind, a.hz), make_llm(a.model))
        print("\n" + net)
    elif a.cmd in ("spoon", "reimagined-spoon"):
        _spoon(a)
    elif a.cmd == "patents":
        from .patents import search_remote, PatentDB, figure_links
        rows = search_remote(a.query, a.n)
        PatentDB(a.db).add(rows)
        for r in rows:
            print(r["patent_id"], r["patent_date"], r["patent_title"])
            print("   ", figure_links(r["patent_id"])["google_patents"])


if __name__ == "__main__":
    sys.exit(main())
