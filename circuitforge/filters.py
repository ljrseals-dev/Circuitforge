"""Active filter design: Butterworth cascades of unity-gain Sallen-Key stages, E24 snapping."""
import math
from dataclasses import replace
from .netlist import Circuit

E24 = [1, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2, 2.2, 2.4, 2.7, 3, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2,
       6.8, 7.5, 8.2, 9.1, 10]


def snap(v: float) -> float:
    d = 10 ** math.floor(math.log10(v)); m = v / d
    return min(E24, key=lambda e: abs(math.log(m / e))) * d


def butterworth_q(n: int) -> list[float]:
    return [1 / (2 * math.sin((2 * k - 1) * math.pi / (2 * n))) for k in range(1, n // 2 + 1)]


def min_order(pass_hz, pass_db, stop_hz, stop_db, margin=0.9, nmax=20):
    """Smallest Butterworth order meeting droop<=pass_db at pass_hz and loss>=stop_db at stop_hz.
    fc is set so droop at pass_hz is margin*pass_db. Returns (n, fc_hz) or raises ValueError."""
    for n in range(1, nmax + 1):
        fc = pass_hz / ((10 ** (pass_db * margin / 10) - 1) ** (1 / (2 * n)))
        if 10 * math.log10(1 + (stop_hz / fc) ** (2 * n)) >= stop_db:
            return n, fc
    raise ValueError(f"no Butterworth order <= {nmax} meets the mask")


def sallen_key_butterworth(n: int, fc: float, R: float = 10e3, gain: float = 1e6) -> str:
    """V1 in -> n-th order low-pass -> node 'out'. Ideal op-amps (E elements) as unity followers."""
    lines, prev, r, c, e = ["V1 in 0 AC 1"], "in", 0, 0, 0
    stages = [("sk", q) for q in butterworth_q(n)] + ([("rc", None)] if n % 2 else [])
    for i, (kind, q) in enumerate(stages, 1):
        out = "out" if i == len(stages) else f"s{i}"
        e += 1
        if kind == "sk":
            c2 = 1 / (4 * math.pi * q * R * fc); c1 = 4 * q * q * c2
            r += 2; c += 2
            lines += [f"R{r-1} {prev} a{i} {R:.6g}", f"R{r} a{i} b{i} {R:.6g}",
                      f"C{c-1} a{i} {out} {c1:.6g}", f"C{c} b{i} 0 {c2:.6g}",
                      f"E{e} {out} 0 b{i} {out} {gain:g}"]
        else:
            r += 1; c += 1
            lines += [f"R{r} {prev} b{i} {R:.6g}", f"C{c} b{i} 0 {1 / (2 * math.pi * R * fc):.6g}",
                      f"E{e} {out} 0 b{i} {out} {gain:g}"]
        prev = out
    return "\n".join(lines) + "\n"


def snap_e24(circ: Circuit) -> Circuit:
    return Circuit([replace(k, value=snap(k.value)) if k.kind in "RC" else k for k in circ.components])


def best_e24(n: int, fc: float, mask, R: float = 10e3, span=(0.90, 1.15), steps=51):
    """Scan the design corner and keep the E24-snapped build with the most mask margin.
    Returns (circuit, slack_db); slack<0 means no E24 build passes the mask."""
    import numpy as np
    from .mask import check_mask
    best = (None, -1e9)
    for s in np.linspace(*span, steps):
        c = snap_e24(Circuit.parse(sallen_key_butterworth(n, fc * s, R)))
        rows = check_mask(c, mask).rows
        slack = min(min([(r["gain_db"] - r["lo"]) if r["lo"] is not None else 1e9,
                         (r["hi"] - r["gain_db"]) if r["hi"] is not None else 1e9]) for r in rows)
        if slack > best[1]:
            best = (c, slack)
    return best
