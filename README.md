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

## reimagined-spoon (retrieval agent)
Repo: https://github.com/Ljrseals-dev/reimagined-spoon. `pip install -e .` keeps `python -m circuitforge.cli` working.

    python -m circuitforge.cli spoon "low-pass filter" --demo            # cited sources + seed netlists
    python -m circuitforge.cli reimagined-spoon "low-pass filter" --demo --json
    python -m circuitforge.cli spoon "amplifier" --data ./archive        # newsprint.db / fiche.db / patents.db

- **Newsprint** (`newsprint.py`): FTS index of open-licensed articles; `extract_circuits` finds netlist lines (0.95) or guesses an R+C from prose (<=0.65).
- **Microfiche** (`microfiche.py`): per-page OCR index with page-image links.
- **Toys** (`toys.py`): spring/snap kit dialect -> `Circuit`, plus "connect spring A to B" build steps. Topology + nominal values only.
- **Spoon** (`reimagined_spoon.py`): `ReimaginedSpoon.scoop()` returns cited `Source`s and seed netlists; `.design()` feeds them to `agent.design`.
- Anything under 0.8 confidence prints **needs human review**. Every source has a url or a note. `--demo` data is synthetic.
- Fetching goes through `cache.Cache`: descriptive User-Agent, robots.txt, at most 1 request/second. Tests never use the network.

## v0.2 research upgrades
    python -m circuitforge.cli dossier --out dx21_dossier --e24      # design to the DX21 mask + write everything
    python -m circuitforge.cli export file.spice kicad|bom           # KiCad .net / BOM from any netlist
    python -m circuitforge.cli archive ia "crystal radio" --db news.db   # openly licensed Internet Archive items
    python -m circuitforge.cli archive loc "radio" --from 1930 --to 1935 # public-domain newspapers (<= 1963)

- **Active filters:** `E` (ideal op-amp / VCVS) in netlists, solver and ERC; `filters.py` builds Butterworth Sallen-Key cascades, finds the minimum order for a mask, and finds the best E24-snapped build.
- **Masks and tolerance:** `mask.py` (gain limits at frequencies) and a seeded Monte Carlo yield.
- **Second opinion:** `spice_backend.ngspice_check` runs ngspice if installed; otherwise the dossier says the cross-check was NOT run.
- **KiCad:** `kicad.py` writes `.net` + BOM. Not tested against a live KiCad; the op-amp pin map is our convention.
- **Patent figures:** `patents.index_patent_figures` indexes drawing links and captions (link only). The patent page layout is assumed, not verified live.
- **Archives:** `archives.py`. API response shapes are from memory and unverified against live servers. 1985 newspapers are not open: they are refused, and you link to them as `Source`s.
- **Dossier:** `dossier.build_dossier` writes netlist, KiCad net, BOM, sweep, sources, report, Monte Carlo and a sha256 manifest (deterministic).
