"""AC small-signal solver (modified nodal analysis). No ngspice needed."""
import numpy as np
from .netlist import Circuit, GROUND


def ac_sweep(circ: Circuit, freqs) -> dict[str, np.ndarray]:
    """Return {node: complex voltage array}. Sources use their value as AC amplitude."""
    freqs = np.asarray(freqs, float)
    nodes = circ.nodes
    idx = {n: i for i, n in enumerate(nodes)}
    vs = [k for k in circ.components if k.kind == "V"]
    es = [k for k in circ.components if k.kind == "E"]
    size = len(nodes) + len(vs) + len(es)
    out = {n: np.full(len(freqs), np.nan, complex) for n in nodes}
    for fi, f in enumerate(freqs):
        w = 2 * np.pi * f
        A = np.zeros((size, size), complex)
        z = np.zeros(size, complex)
        for k in circ.components:
            if k.kind in ("V", "E"):
                continue
            y = {"R": 1 / k.value, "C": 1j * w * k.value, "L": 1 / (1j * w * k.value)}[k.kind]
            ia, ib = idx.get(k.a), idx.get(k.b)
            if ia is not None: A[ia, ia] += y
            if ib is not None: A[ib, ib] += y
            if ia is not None and ib is not None:
                A[ia, ib] -= y; A[ib, ia] -= y
        for j, k in enumerate(vs):
            r = len(nodes) + j
            if k.a not in GROUND: A[idx[k.a], r] += 1; A[r, idx[k.a]] += 1
            if k.b not in GROUND: A[idx[k.b], r] -= 1; A[r, idx[k.b]] -= 1
            z[r] = k.value
        for j, k in enumerate(es):
            r = len(nodes) + len(vs) + j
            ia, ib, ic, id_ = (idx.get(q) for q in (k.a, k.b, k.c, k.d))
            if ia is not None: A[ia, r] += 1; A[r, ia] += 1
            if ib is not None: A[ib, r] -= 1; A[r, ib] -= 1
            if ic is not None: A[r, ic] -= k.value
            if id_ is not None: A[r, id_] += k.value
        try:
            x = np.linalg.solve(A, z)
        except np.linalg.LinAlgError:
            continue
        for n in nodes:
            out[n][fi] = x[idx[n]]
    return out


def gain_db(v_out, v_in=1.0):
    return 20 * np.log10(np.maximum(np.abs(v_out) / v_in, 1e-12))
