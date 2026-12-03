"""C. Toy electronics: spring/snap kits as topology + nominal values; dialect -> Circuit -> build steps.

Dialect (one statement per line, '#' comments):
    kit NAME            license TEXT        source URL-or-note      tags a b c
    part REF KIND VALUE                 e.g. part R1 R 1k   (KIND: R C L V)
    connect PIN PIN [PIN...]            e.g. connect R1.2 C1.1   (GND = ground rail; 'to'/'spring' ignored)
    net NAME PIN                        name a net, e.g. net out R1.2
"""
import re
from dataclasses import dataclass, field
from .netlist import Circuit, Component, parse_value
from .provenance import Source


@dataclass
class Kit:
    name: str
    parts: dict = field(default_factory=dict)       # ref -> (kind, value)
    links: list = field(default_factory=list)       # lists of pins
    names: dict = field(default_factory=dict)       # net name -> pin
    license: str = "unknown"
    source: str = ""
    tags: list = field(default_factory=list)
    description: str = ""

    def pins(self):
        return [f"{r}.{n}" for r in self.parts for n in (1, 2)]

    def _nets(self) -> dict[str, str]:
        parent: dict[str, str] = {}
        def find(x):
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]; x = parent[x]
            return x
        for p in self.pins() + ["GND"]:
            find(p)
        for link in self.links:
            for p in link[1:]:
                parent[find(p)] = find(link[0])
        label: dict[str, str] = {}
        for n, p in self.names.items():
            root = find(p)
            if label.get(root, n) != n:
                raise ValueError(f"net {root} named both {label[root]!r} and {n!r}")
            label[root] = n
        label.setdefault(find("GND"), "0")
        if label[find("GND")] != "0":
            raise ValueError("ground rail cannot be given another name")
        out, k = {}, 0
        for p in self.pins() + ["GND"]:
            root = find(p)
            if root not in label:
                k += 1; label[root] = f"n{k}"
            out[p] = label[root]
        return out

    def to_circuit(self) -> Circuit:
        nets = self._nets()
        return Circuit([Component(r, k, nets[f"{r}.1"], nets[f"{r}.2"], v)
                        for r, (k, v) in self.parts.items()])

    def build_instructions(self) -> list[str]:
        letters = {}
        for i, p in enumerate(self.pins()):
            letters[p] = chr(65 + i) if i < 26 else chr(65 + i // 26 - 1) + chr(65 + i % 26)
        groups: dict[str, list[str]] = {}
        for p, n in self._nets().items():
            groups.setdefault(n, []).append(p)
        steps = []
        for n, ps in groups.items():
            pins = [p for p in ps if p != "GND"]
            if n == "0":
                steps += [f"Connect spring {letters[p]} ({p}) to the ground rail" for p in pins]
            else:
                steps += [f"Connect spring {letters[a]} to {letters[b]} ({a} to {b})"
                          for a, b in zip(pins, pins[1:])]
        return [f"Step {i}: {s}" for i, s in enumerate(steps, 1)]

    def matches(self, query: str) -> bool:
        hay = " ".join([self.name, self.description] + self.tags).lower()
        return any(w in hay for w in re.findall(r"\w{3,}", query.lower()))

    def to_source(self) -> Source:
        url = self.source if self.source.startswith("http") else None
        return Source("toy", self.name, self.name, None, url, self.license,
                      note="" if url else (self.source or "hand-authored topology, nominal values only"))


def parse_dialect(text: str) -> Kit:
    kit = Kit("unnamed")
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#")[0].strip()
        if not line:
            continue
        tok = line.split()
        cmd, args = tok[0].lower(), tok[1:]
        if cmd == "kit": kit.name = " ".join(args)
        elif cmd == "license": kit.license = " ".join(args)
        elif cmd == "source": kit.source = " ".join(args)
        elif cmd == "tags": kit.tags = args
        elif cmd == "part":
            if len(args) != 3 or args[1].upper() not in "RCLV":
                raise ValueError(f"line {n}: expected 'part REF KIND VALUE'")
            kit.parts[args[0].upper()] = (args[1].upper(), parse_value(args[2]))
        elif cmd == "connect":
            pins = [a.upper() for a in args if a.lower() not in ("to", "spring")]
            if len(pins) < 2: raise ValueError(f"line {n}: connect needs two or more pins")
            kit.links.append(pins)
        elif cmd == "net":
            if len(args) != 2: raise ValueError(f"line {n}: expected 'net NAME PIN'")
            kit.names[args[0].lower()] = args[1].upper()
        else:
            raise ValueError(f"line {n}: unknown statement {cmd!r}")
    valid = set(kit.pins()) | {"GND"}
    for p in [p for l in kit.links for p in l] + list(kit.names.values()):
        if p not in valid:
            raise ValueError(f"unknown pin {p!r} in kit {kit.name!r}")
    return kit


BUILTIN_KITS = [parse_dialect("""
kit rc-lowpass-demo
license CC0-1.0
source hand-authored original topology with nominal values; not taken from any commercial manual
tags rc lowpass filter toy snap spring starter
part V1 V 1
part R1 R 1k
part C1 C 159.15n
connect V1.1 R1.1
connect R1.2 C1.1
connect V1.2 C1.2 GND
net in V1.1
net out R1.2
""")]
BUILTIN_KITS[0].description = "Starter RC low-pass: source, resistor, capacitor to ground (about 1 kHz)."
