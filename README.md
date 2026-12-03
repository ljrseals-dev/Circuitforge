# CircuitForge

Circuits as code, with a verifiable score, patent search, and an LLM design loop.

    pip install numpy anthropic pytest
    python -m pytest tests                                   # sanity check
    python -m circuitforge.cli eval examples_rc_lowpass.spice --kind lowpass --hz 1000
    python -m circuitforge.cli export examples_rc_lowpass.spice dot     # Graphviz diagram
    python -m circuitforge.cli export examples_rc_lowpass.spice skidl   # -> KiCad netlist via SKiDL
    ANTHROPIC_API_KEY=... python -m circuitforge.cli design --kind lowpass --hz 2500
    PATENTSVIEW_API_KEY=... python -m circuitforge.cli patents "active band-pass filter"

## Modules
- `netlist.py`  parse SPICE-style R/C/L/V netlists, ERC, export SPICE / Graphviz / SKiDL
- `sim.py`      AC solver (numpy MNA), no ngspice required
- `reward.py`   reward = parses (0.2) + ERC clean (0.2) + spec closeness (0.6). Usable as an RLVR reward
- `agent.py`    propose -> verify -> feed errors back; `propose` is any callable (Claude by default)
- `patents.py`  PatentsView search, Google Patents/USPTO figure links, local SQLite FTS index

## Limits / next steps
- Passive R/C/L only. Add op-amps/transistors by wiring in ngspice (PySpice) behind `sim.py`.
- Patent drawings are images; turning them into netlists needs a vision model plus human review.
- Use patents for prior-art research; don't copy claimed designs.
