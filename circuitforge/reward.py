"""Verifiable reward: parses? passes ERC? meets the frequency-response spec?"""
from dataclasses import dataclass, field
import numpy as np
from .netlist import Circuit
from .sim import ac_sweep, gain_db


@dataclass
class Spec:
    kind: str            # lowpass | highpass | bandpass
    f_hz: float          # -3 dB corner (low/high) or center frequency (band)
    output: str = "out"
    tol: float = 0.10    # relative tolerance for full marks


@dataclass
class Result:
    total: float = 0.0
    notes: list = field(default_factory=list)
    measured_hz: float | None = None


def measure(circ: Circuit, spec: Spec):
    f = np.logspace(0, 8, 1200)
    v = ac_sweep(circ, f)[spec.output]
    g = gain_db(v)
    if np.isnan(g).any():
        return None
    pk = int(np.argmax(g))
    if spec.kind == "bandpass":
        return float(f[pk])
    if spec.kind == "lowpass":
        below = np.where((g < g[pk] - 3) & (np.arange(len(g)) > pk))[0]
    else:
        below = np.where((g < g[pk] - 3) & (np.arange(len(g)) < pk))[0]
        below = below[-1:] if len(below) else below
    if not len(below):
        return None
    return float(f[below[0]] if spec.kind == "lowpass" else f[below[0]])


def score(netlist_text: str, spec: Spec) -> Result:
    r = Result()
    try:
        circ = Circuit.parse(netlist_text)
    except ValueError as e:
        r.notes.append(f"parse error: {e}"); return r
    r.total += 0.2
    errs = circ.erc()
    if errs:
        r.notes += [f"ERC: {e}" for e in errs]; return r
    r.total += 0.2
    if spec.output not in circ.nodes:
        r.notes.append(f"output node '{spec.output}' not in circuit; nodes={circ.nodes}"); return r
    m = measure(circ, spec)
    if m is None:
        r.notes.append(f"no {spec.kind} behaviour detected at '{spec.output}'"); return r
    r.measured_hz = m
    err = abs(np.log10(m / spec.f_hz))        # decades off
    tol = abs(np.log10(1 + spec.tol))
    r.total += 0.6 * (1.0 if err <= tol else float(np.exp(-(err - tol) * 3)))
    r.notes.append(f"measured {spec.kind} corner {m:.4g} Hz vs target {spec.f_hz:.4g} Hz")
    return r
