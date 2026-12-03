"""Case study: 1985 Yamaha DX21. Block diagram + a verified illustrative output filter + cited sources.

NOT Yamaha's schematic (the service manual is proprietary). The block diagram uses publicly documented
parts; the RC filter is an original CircuitForge design that the verifier scores. Run from repo root:
    PYTHONPATH=. python examples/yamaha_dx21.py out.svg
"""
import json, sys
from circuitforge import Circuit, Source, Spec, score
from circuitforge.reward import measure

SOURCES = [
    Source("patent", "US4018121", "Method of synthesizing a musical sound (Chowning; licensed to Nippon Gakki/Yamaha)",
           "1977", "https://patents.google.com/patent/US4018121A", "unknown",
           note="the FM technique behind the DX series; prior-art reading only"),
    Source("newspaper", "muzines-21-today-9101", "21 Today, Simon Trask, Electronics & Music Maker", "1985-08",
           "https://www.muzines.co.uk/articles/21-today/9101", "unknown",
           note="period trade MAGAZINE (not a newspaper); copyrighted, link only"),
    Source("newspaper", "muzines-dx21-12t", "Yamaha DX21 Synth, Mark Jenkins, One Two Testing", "1985-08",
           "https://www.muzines.co.uk/articles/yamaha-dx21-synth/11837", "unknown",
           note="period trade MAGAZINE; copyrighted, link only"),
    Source("manual", "dx21-chips", "DX21 hardware: Hitachi HD63B03XP CPU, YM2164 (OPP), YM3012 DAC", "1985",
           "https://en.wikipedia.org/wiki/Yamaha_DX21", "CC-BY-SA-4.0"),
]

NET = "V1 in 0 AC 1\nR1 in out 1k\nC1 out 0 7.958n\n"
SPEC = Spec("lowpass", 20000)


def svg(measured, reward):
    box = lambda x, y, w, h, t1, t2="": (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#eef3fb" stroke="#2f4b7c"/>'
        f'<text x="{x+w/2}" y="{y+h/2-(6 if t2 else -4)}" text-anchor="middle" font-size="13" font-weight="bold">{t1}</text>'
        + (f'<text x="{x+w/2}" y="{y+h/2+12}" text-anchor="middle" font-size="11">{t2}</text>' if t2 else ""))
    arrow = lambda x1, x2, y: (f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="#2f4b7c" stroke-width="2" '
                               f'marker-end="url(#a)"/>')
    p = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 640" font-family="Helvetica,Arial,sans-serif">',
         '<defs><marker id="a" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
         '<path d="M0,0 L10,4 L0,8 z" fill="#2f4b7c"/></marker></defs>',
         '<rect width="940" height="640" fill="#ffffff"/>',
         '<text x="470" y="32" text-anchor="middle" font-size="20" font-weight="bold">Yamaha DX21 (1985): signal path</text>',
         '<text x="470" y="52" text-anchor="middle" font-size="12" fill="#555">block diagram from public chip documentation, not the service-manual schematic</text>']
    xs = [20, 190, 360, 560, 730]
    blocks = [("Keys / panel", "61 keys, MIDI"), ("HD63B03XP", "CPU (6803-derived)"),
              ("YM2164 (OPP)", "4-op FM, 8 voices"), ("YM3012", "DAC"), ("Analog chorus", "BBD board")]
    for x, (a, b) in zip(xs, blocks):
        p.append(box(x, 90, 150 if x != 560 else 130, 70, a, b))
    for x1, x2 in [(170, 190), (340, 360), (510, 560), (690, 730)]:
        p.append(arrow(x1, x2, 125))
    p.append(arrow(880, 925, 125)); p.append('<text x="900" y="112" text-anchor="middle" font-size="11">audio out</text>')
    p.append('<text x="435" y="190" text-anchor="middle" font-size="11" fill="#7a1f1f">FM method: US 4,018,121 (Chowning; licensed to Yamaha)</text>')
    p.append('<line x1="435" y1="162" x2="435" y2="178" stroke="#7a1f1f" stroke-dasharray="4"/>')
    # schematic
    p.append('<text x="470" y="250" text-anchor="middle" font-size="16" font-weight="bold">Illustrative DAC reconstruction filter (CircuitForge design, verified)</text>')
    p.append('<g stroke="#222" stroke-width="2" fill="none">'
             '<line x1="120" y1="400" x2="250" y2="400"/>'            # in wire
             '<rect x="250" y="385" width="90" height="30" fill="#fff"/>'  # R1
             '<line x1="340" y1="400" x2="640" y2="400"/>'
             '<line x1="520" y1="400" x2="520" y2="440"/>'              # to C
             '<line x1="500" y1="440" x2="540" y2="440"/><line x1="500" y1="452" x2="540" y2="452"/>'
             '<line x1="520" y1="452" x2="520" y2="520"/>'
             '<line x1="120" y1="520" x2="640" y2="520"/>'              # ground rail
             '<circle cx="120" cy="460" r="22" fill="#fff"/><line x1="120" y1="400" x2="120" y2="438"/>'
             '<line x1="120" y1="482" x2="120" y2="520"/></g>')
    p.append('<path d="M108,462 q6,-14 12,0 t12,0" fill="none" stroke="#222" stroke-width="2"/>')
    t = lambda x, y, s, a="middle": f'<text x="{x}" y="{y}" text-anchor="{a}" font-size="13">{s}</text>'
    p += [t(295, 378, "R1 = 1 kΩ"), t(560, 450, "C1 = 7.958 nF", "start"), t(120, 392, "in", "end"),
          t(80, 465, "V1", "end"), t(640, 392, "out", "start"), t(380, 540, "0 (ground)"),
          t(470, 590, f"AC solve: −3 dB corner {measured:,.0f} Hz vs 20,000 Hz target, reward {reward:.2f}"),
          t(470, 610, "Chip sample rate ~55.9 kHz (YM2151 family), so the filter sits below Nyquist. Real board values not published here.")]
    return "\n".join(p + ["</svg>"])


if __name__ == "__main__":
    r = score(NET, SPEC)
    hz = measure(Circuit.parse(NET), SPEC)
    open(sys.argv[1] if len(sys.argv) > 1 else "yamaha_dx21_diagram.svg", "w").write(svg(hz, r.total))
    print(json.dumps({"reward": r.total, "corner_hz": hz, "netlist": NET,
                      "sources": [s.__dict__ for s in SOURCES]}, indent=2))
