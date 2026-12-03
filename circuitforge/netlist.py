"""Tiny SPICE-style netlist parser, ERC, and exporters (SPICE, Graphviz, SKiDL)."""
from __future__ import annotations
import re
from dataclasses import dataclass, field

_NUM = re.compile(r"([-+]?\d*\.?\d+(?:e[-+]?\d+)?)(meg|[tgkmunpf])?[a-z]*$")
_SCALE = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3,
          "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}
GROUND = {"0", "gnd"}


def parse_value(text: str) -> float:
    m = _NUM.match(text.strip().lower())
    if not m:
        raise ValueError(f"bad value: {text!r}")
    return float(m.group(1)) * _SCALE.get(m.group(2), 1.0)


@dataclass
class Component:
    name: str
    kind: str          # R, C, L, V
    a: str
    b: str
    value: float       # ohm / farad / henry / AC amplitude


@dataclass
class Circuit:
    components: list[Component] = field(default_factory=list)

    @classmethod
    def parse(cls, text: str) -> "Circuit":
        c = cls()
        for n, raw in enumerate(text.splitlines(), 1):
            line = raw.split(";")[0].strip()
            if not line or line.startswith(("*", ".", "#")):
                continue
            tok = line.split()
            kind = tok[0][0].upper()
            if kind not in "RCLV" or len(tok) < 4:
                raise ValueError(f"line {n}: unsupported or malformed: {raw!r}")
            rest = [t for t in tok[3:] if t.lower() not in ("ac", "dc")]
            a, b = (t.lower() for t in tok[1:3])
            c.components.append(Component(tok[0].upper(), kind, a, b, parse_value(rest[0])))
        return c

    @property
    def nodes(self) -> list[str]:
        seen = []
        for k in self.components:
            for n in (k.a, k.b):
                if n not in GROUND and n not in seen:
                    seen.append(n)
        return seen

    def erc(self) -> list[str]:
        """Electrical rule check. Returns a list of error strings (empty = clean)."""
        errs, comps = [], self.components
        if not comps:
            return ["empty circuit"]
        if not any(n in GROUND for k in comps for n in (k.a, k.b)):
            errs.append("no ground node (use node 0)")
        if not any(k.kind == "V" for k in comps):
            errs.append("no voltage source")
        names = [k.name for k in comps]
        errs += [f"duplicate reference {n}" for n in set(names) if names.count(n) > 1]
        for k in comps:
            if k.a == k.b:
                errs.append(f"{k.name} has both pins on node {k.a}")
            if k.value <= 0 and k.kind != "V":
                errs.append(f"{k.name} has non-positive value")
        count: dict[str, int] = {}
        for k in comps:
            for n in (k.a, k.b):
                count[n] = count.get(n, 0) + 1
        errs += [f"node '{n}' is dangling (one connection)" for n, v in count.items()
                 if v < 2 and n not in GROUND]
        # connectivity: every node must reach ground through some path
        adj: dict[str, set] = {}
        for k in comps:
            adj.setdefault(k.a, set()).add(k.b)
            adj.setdefault(k.b, set()).add(k.a)
        start = next((n for n in adj if n in GROUND), None)
        if start:
            seen, stack = {start}, [start]
            while stack:
                for m in adj[stack.pop()]:
                    if m not in seen:
                        seen.add(m); stack.append(m)
            errs += [f"node '{n}' not connected to ground" for n in adj if n not in seen]
        return errs

    def to_spice(self, title="circuitforge") -> str:
        lines = [f"* {title}"]
        for k in self.components:
            v = f"AC {k.value}" if k.kind == "V" else f"{k.value:g}"
            lines.append(f"{k.name} {k.a} {k.b} {v}")
        return "\n".join(lines + [".end"])

    def to_dot(self) -> str:
        """Graphviz: nodes are circles, components are boxes. `dot -Tsvg` to render."""
        out = ["graph circuit {", "  rankdir=LR;"]
        for n in self.nodes + ["0"]:
            out.append(f'  "{n}" [shape=circle];')
        for k in self.components:
            lab = f"{k.name}\\n{k.value:g}"
            out.append(f'  "{k.name}" [shape=box,label="{lab}"];')
            out.append(f'  "{k.a}" -- "{k.name}"; "{k.name}" -- "{k.b}";')
        return "\n".join(out + ["}"])

    def to_skidl(self) -> str:
        """Python/SKiDL script that builds this circuit as a KiCad netlist."""
        lines = ["from skidl import *", ""]
        lib = {"R": "Device:R", "C": "Device:C", "L": "Device:L", "V": "pspice:VSOURCE"}
        for n in self.nodes:
            lines.append(f"n_{n} = Net('{n}')")
        lines.append("gnd = Net('GND')\n")
        nm = lambda n: "gnd" if n in GROUND else f"n_{n}"
        for k in self.components:
            v = f", value='{k.value:g}'" if k.kind != "V" else ""
            lines.append(f"{k.name.lower()} = Part('{lib[k.kind].split(':')[0]}', "
                         f"'{lib[k.kind].split(':')[1]}', ref='{k.name}'{v})")
            lines.append(f"{k.name.lower()}[1] += {nm(k.a)}; {k.name.lower()}[2] += {nm(k.b)}")
        return "\n".join(lines + ["", "generate_netlist()"])
