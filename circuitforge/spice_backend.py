"""Second opinion: run the same netlist through ngspice when installed. None = not available."""
import re, shutil, subprocess


def ngspice_check(circ, mask, tol_db=0.1):
    exe = shutil.which("ngspice")
    if exe is None:
        return None
    from .mask import gains_at
    mine = gains_at(circ, [l.f_hz for l in mask.limits], mask.output)
    rows = []
    for l, m in zip(mask.limits, mine):
        deck = (circ.to_spice().replace(".end", "") +
                f".control\nac lin 1 {l.f_hz:g} {l.f_hz:g}\nprint vdb({mask.output})\n.endc\n.end\n")
        out = subprocess.run([exe, "-b"], input=deck, capture_output=True, text=True, timeout=60).stdout
        mt = re.search(r"vdb\(\w+\)\s*=\s*([-+]?\d*\.?\d+(?:e[-+]?\d+)?)", out, re.I)
        if not mt:
            rows.append({"f_hz": l.f_hz, "ours_db": float(m), "ngspice_db": None, "ok": False}); continue
        g = float(mt.group(1))
        rows.append({"f_hz": l.f_hz, "ours_db": float(m), "ngspice_db": g, "ok": abs(g - m) <= tol_db})
    return {"tool": exe, "tol_db": tol_db, "agree": all(r["ok"] for r in rows), "rows": rows}
