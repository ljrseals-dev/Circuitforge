"""Reproducible research dossier: one folder with netlists, sweep, mask + Monte Carlo, sources, hashes."""
import csv, hashlib, io, json, os, platform
import numpy as np
from .kicad import to_bom_csv, to_kicad_net
from .mask import Mask, check_mask, gains_at, monte_carlo
from .sim import ac_sweep
from .spice_backend import ngspice_check

VERSION = "0.2.0"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build_dossier(circ, mask: Mask, sources, out_dir: str, title="circuit", tol=0.05, mc_n=300, seed=0) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    res = check_mask(circ, mask)
    mc = {f"{t:g}": monte_carlo(circ, mask, t, mc_n, seed) for t in sorted({0.01, tol})}
    ng = ngspice_check(circ, mask)
    f = np.logspace(2, 6, 200)
    v = ac_sweep(circ, f)[mask.output]
    sweep = io.StringIO(); w = csv.writer(sweep); w.writerow(["freq_hz", "gain_db", "phase_deg"])
    g = gains_at(circ, f, mask.output)
    for fi, gi, vi in zip(f, g, v):
        w.writerow([f"{fi:.6g}", f"{gi:.4f}", f"{np.degrees(np.angle(vi)):.3f}"])
    src = io.StringIO(); w = csv.writer(src)
    w.writerow(["kind", "id", "title", "date", "url", "license", "confidence", "needs_human_review", "note"])
    for s in sources:
        w.writerow([s.kind, s.id, s.title, s.date or "", s.url or "", s.license or "", s.confidence,
                    s.needs_review, s.note])
    mask_rows = "\n".join(f"| {r['name']} | {r['f_hz']:g} Hz | {r['gain_db']:.2f} dB | "
                          f"{'>= %g' % r['lo'] if r['lo'] is not None else ''}"
                          f"{'<= %g' % r['hi'] if r['hi'] is not None else ''} dB | {'pass' if r['ok'] else 'FAIL'} |"
                          for r in res.rows)
    mc_rows = "\n".join(f"| +/-{float(t)*100:g}% | {m['yield']*100:.0f}% of {m['n']} |" for t, m in mc.items())
    ng_txt = ("ngspice not installed here: cross-check NOT run." if ng is None else
              f"ngspice cross-check {'agrees' if ng['agree'] else 'DISAGREES'} within {ng['tol_db']} dB.")
    review = [s for s in sources if s.needs_review]
    report = f"""# {title}

Verdict at nominal values: **{'PASS' if res.passed else 'FAIL'}**

| Check | Frequency | Gain | Limit | Result |
|---|---|---|---|---|
{mask_rows}

Monte Carlo yield (uniform tolerance on every R and C, seed {seed}):

| Tolerance | Yield |
|---|---|
{mc_rows}

{ng_txt}

Parts: {len(circ.components)} components (see bom.csv). The ideal op-amps (E elements) must be replaced by real
parts; real op-amp gain-bandwidth, noise and supply limits are NOT modelled.

## Sources
{chr(10).join(f"- [{s.kind}] {s.title} ({s.date or 'n.d.'}), license {s.license or 'n/a'}: {s.url or s.note}" + (" **needs human review**" if s.needs_review else "") for s in sources)}
{"" if not review else chr(10) + str(len(review)) + " source(s) flagged for human review (confidence < 0.8)."}

Patents are for prior-art research. Do not copy claimed designs; check claims with an attorney.
"""
    files = {"netlist.cir": circ.to_spice(title).encode(), "circuit.net": to_kicad_net(circ, title).encode(),
             "bom.csv": to_bom_csv(circ).encode(), "sweep.csv": sweep.getvalue().encode(),
             "sources.csv": src.getvalue().encode(), "report.md": report.encode(),
             "montecarlo.json": json.dumps(mc, indent=2, sort_keys=True).encode(),
             "mask.json": json.dumps(res.rows, indent=2).encode()}
    for n, b in files.items():
        with open(os.path.join(out_dir, n), "wb") as fh:
            fh.write(b)
    manifest = {"circuitforge": VERSION, "python": platform.python_version(), "numpy": np.__version__,
                "seed": seed, "files": {n: _sha(b) for n, b in sorted(files.items())}}
    with open(os.path.join(out_dir, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=2, sort_keys=True)
    return {"passed": res.passed, "mask": res.rows, "montecarlo": mc, "ngspice": ng, "manifest": manifest,
            "dir": out_dir}
