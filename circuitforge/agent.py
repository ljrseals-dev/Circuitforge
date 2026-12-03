"""Design agent: LLM proposes a netlist, the verifier scores it, feedback loops back."""
import re
from .reward import Spec, score

PROMPT = """Design a circuit. Spec: {kind} filter, {f:g} Hz {what}. Output node must be named 'out'.
Reply with ONE ```spice block. Allowed: R, C, L, V lines like `R1 in out 1k`, `C1 out 0 100n`,
and a source `V1 in 0 AC 1`. Node 0 is ground.{fb}"""


def extract(text: str) -> str:
    m = re.search(r"```(?:spice)?\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip()


def make_llm(model="claude-sonnet-5-5"):
    import anthropic
    client = anthropic.Anthropic()
    def call(prompt):
        r = client.messages.create(model=model, max_tokens=800,
                                   messages=[{"role": "user", "content": prompt}])
        return r.content[0].text
    return call


def design(spec: Spec, propose, max_iters=6, target=0.95, context=""):
    """propose(prompt)->text. Returns (best_netlist, best_result). Works with any callable."""
    what = "corner (-3 dB)" if spec.kind != "bandpass" else "center frequency"
    fb, best = (f"\n{context}" if context else ""), ("", None)
    for i in range(max_iters):
        net = extract(propose(PROMPT.format(kind=spec.kind, f=spec.f_hz, what=what, fb=fb)))
        res = score(net, spec)
        print(f"iter {i}: reward={res.total:.2f}  {'; '.join(res.notes)}")
        if best[1] is None or res.total > best[1].total:
            best = (net, res)
        if res.total >= target:
            break
        fb = f"\nPrevious attempt:\n{net}\nVerifier said: {'; '.join(res.notes)}. Fix it."
    return best
