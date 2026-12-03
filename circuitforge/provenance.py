"""Every fact we return carries a Source: a resolvable url, or a note saying why not."""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Source:
    kind: str          # "patent" | "newspaper" | "microfiche" | "toy" | "manual"
    id: str
    title: str
    date: str | None = None       # ISO-8601, partial dates allowed ("1954")
    url: str | None = None
    license: str | None = None    # "public-domain" | SPDX id | "unknown"
    confidence: float = 1.0
    note: str = ""

    def __post_init__(self):
        if not self.url and not self.note:
            raise ValueError(f"Source {self.id!r}: need a url or a note explaining why none exists")

    @property
    def needs_review(self) -> bool:
        return self.confidence < 0.8


@dataclass
class Hit:
    source: Source
    snippet: str = ""
    meta: dict = field(default_factory=dict)
