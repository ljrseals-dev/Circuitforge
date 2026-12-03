"""Spec masks (gain limits at frequencies), checks, and Monte Carlo tolerance yield."""
from dataclasses import dataclass, field, replace
import numpy as np
from .netlist import Circuit
from .sim import ac_sweep, gain_db


@dataclass
class Limit:
    f_hz: float
    lo: float | None = None      # gain must be >= lo dB
    hi: float | None = None      # gain must be <= hi dB
    name: str = ""


@dataclass
class Mask:
    limits: list = field(default_factory=list)
    output: str = "out"


@dataclass
class MaskResult:
    passed: bool
    rows: list = field(default_factory=list)


DX21_MASK = Mask([Limit(1000, lo=-0.5, name="passband at 1 kHz"),
                  Limit(20000, lo=-1.0, name="droop at 20 kHz"),
                  Limit(27965, hi=-20.0, name="loss at Nyquist (27.965 kHz)")])


def gains_at(circ: Circuit, freqs, output="out"):
    src = next(k.value for k in circ.components if k.kind == "V")
    return gain_db(ac_sweep(circ, freqs)[output], src)


def check_mask(circ: Circuit, mask: Mask) -> MaskResult:
    g = gains_at(circ, [l.f_hz for l in mask.limits], mask.output)
    rows = []
    for l, v in zip(mask.limits, g):
        ok = bool(np.isfinite(v) and (l.lo is None or v >= l.lo) and (l.hi is None or v <= l.hi))
        rows.append({"name": l.name, "f_hz": l.f_hz, "gain_db": float(v), "lo": l.lo, "hi": l.hi, "ok": ok})
    return MaskResult(all(r["ok"] for r in rows), rows)


def monte_carlo(circ: Circuit, mask: Mask, tol=0.05, n=300, seed=0) -> dict:
    """Uniform +/-tol on every R and C. Returns yield and the worst gain seen at each limit."""
    rng = np.random.default_rng(seed)
    ok, worst = 0, {l.name: None for l in mask.limits}
    for _ in range(n):
        c2 = Circuit([replace(k, value=k.value * (1 + rng.uniform(-tol, tol))) if k.kind in "RC" else k
                      for k in circ.components])
        res = check_mask(c2, mask); ok += res.passed
        for l, r in zip(mask.limits, res.rows):
            w = worst[l.name]; g = r["gain_db"]
            worst[l.name] = g if w is None else (min(w, g) if l.lo is not None else max(w, g))
    return {"tol": tol, "n": n, "seed": seed, "yield": ok / n, "worst_gain_db": worst}
