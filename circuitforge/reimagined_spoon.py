"""D. ReimaginedSpoon: scoop prior art from newsprint + microfiche + toys + patents, cited."""
import json
from dataclasses import dataclass, field
from .agent import design as _design
from .newsprint import extract_circuits
from .patents import figure_links
from .provenance import Hit, Source
from .reward import Spec
from .textindex import fts_query
from .toys import BUILTIN_KITS


@dataclass
class Seed:
    netlist: str
    source: Source
    confidence: float

    @property
    def needs_review(self) -> bool:
        return self.confidence < 0.8


@dataclass
class Scoop:
    query: str
    hits: list = field(default_factory=list)
    seeds: list = field(default_factory=list)

    @property
    def sources(self) -> list[Source]:
        seen, out = set(), []
        for h in self.hits:
            if (h.source.kind, h.source.id) not in seen:
                seen.add((h.source.kind, h.source.id)); out.append(h.source)
        return out

    def to_dict(self):
        return {"query": self.query,
                "sources": [dict(s.__dict__, needs_review=s.needs_review) for s in self.sources],
                "snippets": {f"{h.source.kind}:{h.source.id}": h.snippet for h in self.hits},
                "seeds": [{"netlist": s.netlist, "source_id": s.source.id, "confidence": s.confidence,
                           "needs_review": s.needs_review} for s in self.seeds]}

    def to_json(self, indent=2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    def context_for_design(self, max_seeds=3) -> str:
        if not self.seeds:
            return ""
        parts = ["Prior art found (cite it, verify values, do not copy blindly):"]
        for s in sorted(self.seeds, key=lambda s: -s.confidence)[:max_seeds]:
            flag = " [needs human review]" if s.needs_review else ""
            parts.append(f"- {s.source.title} ({s.source.kind}, confidence {s.confidence:.2f}){flag}\n{s.netlist}")
        return "\n".join(parts)


class ReimaginedSpoon:
    def __init__(self, newsprint=None, microfiche=None, toys=None, patents=None):
        self.newsprint, self.microfiche, self.patents = newsprint, microfiche, patents
        self.toys = list(BUILTIN_KITS if toys is None else toys)

    def scoop(self, query: str, k: int = 5) -> Scoop:
        sc = Scoop(query)
        if self.newsprint:
            for h in self.newsprint.search(query, k):
                sc.hits.append(h)
                for ex in extract_circuits(h.meta["text"]):
                    sc.seeds.append(Seed(ex.circuit.to_spice(), h.source, ex.confidence))
        if self.microfiche:
            sc.hits += self.microfiche.search(query, k)
        for kit in [t for t in self.toys if t.matches(query)][:k]:
            src = kit.to_source()
            sc.hits.append(Hit(src, kit.description or kit.name, {"kit": kit.name}))
            sc.seeds.append(Seed(kit.to_circuit().to_spice(), src, 0.9))
        if self.patents and fts_query(query):
            for p in self.patents.search(fts_query(query), k):
                src = Source("patent", p["patent_id"], p["patent_title"], p["patent_date"],
                             figure_links(p["patent_id"])["google_patents"], "unknown",
                             note="prior-art research only; check claims before reuse")
                sc.hits.append(Hit(src, p["patent_title"], p))
        return sc

    def design(self, spec: Spec, propose, query: str | None = None, **kw):
        """Scoop prior art, hand it to agent.design as context. Returns (netlist, result, scoop)."""
        sc = self.scoop(query or f"{spec.kind} filter")
        net, res = _design(spec, propose, context=sc.context_for_design(), **kw)
        return net, res, sc
