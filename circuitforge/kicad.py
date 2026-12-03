"""KiCad netlist (.net, S-expression) and BOM export. No KiCad install needed to write them.

Unverified against a live KiCad: the op-amp pin map below (1=IN+, 2=IN-, 3=OUT) is OUR convention for the
ideal E element; map it to your real op-amp's pins in KiCad. The ideal VCVS has no supply pins.
"""
from .netlist import Circuit, GROUND

LIB = {"R": ("Device", "R", "Resistor_SMD:R_0603_1608Metric"),
       "C": ("Device", "C", "Capacitor_SMD:C_0603_1608Metric"),
       "L": ("Device", "L", "Inductor_SMD:L_0603_1608Metric"),
       "V": ("Simulation_SPICE", "VSOURCE", ""),
       "E": ("Simulation_SPICE", "OPAMP", "")}


def eng(v: float) -> str:
    for s, m in (("M", 1e6), ("k", 1e3), ("", 1), ("m", 1e-3), ("u", 1e-6), ("n", 1e-9), ("p", 1e-12)):
        if v >= m * 0.9995:
            return f"{v / m:.4g}{s}"
    return f"{v:.4g}"


def _pins(k):
    if k.kind == "E":
        return [("1", k.c), ("2", k.d), ("3", k.a)]
    return [("1", k.a), ("2", k.b)]


def to_kicad_net(circ: Circuit, title="circuitforge") -> str:
    comps = []
    for k in circ.components:
        lib, part, fp = LIB[k.kind]
        val = f"gain {k.value:g}" if k.kind == "E" else ("ac 1" if k.kind == "V" else eng(k.value))
        comps.append(f'    (comp (ref "{k.name}") (value "{val}")\n'
                     f'      (footprint "{fp}")\n      (libsource (lib "{lib}") (part "{part}")))')
    nets: dict[str, list] = {}
    for k in circ.components:
        for pin, n in _pins(k):
            nets.setdefault("GND" if n in GROUND else n, []).append((k.name, pin))
    net_s = []
    for code, (n, nodes) in enumerate(nets.items(), 1):
        node_s = " ".join(f'(node (ref "{r}") (pin "{p}"))' for r, p in nodes)
        net_s.append(f'    (net (code "{code}") (name "{n}") {node_s})')
    return (f'(export (version "E")\n  (design (source "{title}") (tool "circuitforge"))\n'
            f'  (components\n' + "\n".join(comps) + '\n  )\n  (nets\n' + "\n".join(net_s) + '\n  )\n)\n')


def to_bom_csv(circ: Circuit) -> str:
    groups: dict = {}
    for k in circ.components:
        key = (k.kind, k.value)
        groups.setdefault(key, []).append(k.name)
    rows = ["qty,refs,kind,value,note"]
    for (kind, v), refs in sorted(groups.items(), key=lambda t: (t[0][0], t[0][1])):
        note = {"V": "virtual test source, not a part", "E": "ideal op-amp: substitute a real part"}.get(kind, "")
        val = f"gain {v:g}" if kind == "E" else eng(v)
        rows.append(f'{len(refs)},"{" ".join(refs)}",{kind},{val},{note}')
    return "\n".join(rows) + "\n"
