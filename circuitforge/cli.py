import argparse, sys
from .netlist import Circuit
from .reward import Spec, score


def main(argv=None):
    p = argparse.ArgumentParser("circuitforge")
    s = p.add_subparsers(dest="cmd", required=True)
    e = s.add_parser("eval", help="score a netlist file")
    e.add_argument("file"); e.add_argument("--kind", default="lowpass")
    e.add_argument("--hz", type=float, required=True); e.add_argument("--out", default="out")
    x = s.add_parser("export", help="netlist -> spice|dot|skidl")
    x.add_argument("file"); x.add_argument("fmt", choices=["spice", "dot", "skidl"])
    d = s.add_parser("design", help="LLM design loop (needs ANTHROPIC_API_KEY)")
    d.add_argument("--kind", default="lowpass"); d.add_argument("--hz", type=float, required=True)
    d.add_argument("--model", default="claude-sonnet-5-5")
    q = s.add_parser("patents", help="search patents (needs PATENTSVIEW_API_KEY)")
    q.add_argument("query"); q.add_argument("--db", default="patents.db"); q.add_argument("--n", type=int, default=15)
    a = p.parse_args(argv)

    if a.cmd == "eval":
        r = score(open(a.file).read(), Spec(a.kind, a.hz, a.out))
        print(f"reward {r.total:.2f}"); [print(" -", n) for n in r.notes]
    elif a.cmd == "export":
        c = Circuit.parse(open(a.file).read())
        print({"spice": c.to_spice, "dot": c.to_dot, "skidl": c.to_skidl}[a.fmt]())
    elif a.cmd == "design":
        from .agent import design, make_llm
        net, r = design(Spec(a.kind, a.hz), make_llm(a.model))
        print("\n" + net)
    elif a.cmd == "patents":
        from .patents import search_remote, PatentDB, figure_links
        rows = search_remote(a.query, a.n)
        PatentDB(a.db).add(rows)
        for r in rows:
            print(r["patent_id"], r["patent_date"], r["patent_title"])
            print("   ", figure_links(r["patent_id"])["google_patents"])


if __name__ == "__main__":
    sys.exit(main())
