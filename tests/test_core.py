from circuitforge import Spec, score
from circuitforge.agent import design
from circuitforge.patents import PatentDB

RC_LP = "V1 in 0 AC 1\nR1 in out 1k\nC1 out 0 159.15n\n"
RC_HP = "V1 in 0 AC 1\nC1 in out 159.15n\nR1 out 0 1k\n"
RLC_BP = "V1 in 0 AC 1\nR1 in a 100\nL1 a out 10m\nC1 out 0 2.533u\nR2 out 0 100k\n"

def test_lowpass():
    r = score(RC_LP, Spec("lowpass", 1000)); assert r.total > 0.95, r

def test_highpass():
    r = score(RC_HP, Spec("highpass", 1000)); assert r.total > 0.95, r

def test_wrong_value_scores_lower():
    assert score(RC_LP.replace("159.15n", "1u"), Spec("lowpass", 1000)).total < 0.9

def test_erc_catches_floating():
    r = score("V1 in 0 AC 1\nR1 in out 1k\n", Spec("lowpass", 1000))
    assert r.total < 0.5 and any("dangling" in n for n in r.notes)

def test_agent_loop_improves():
    answers = iter(["```spice\nV1 in 0 AC 1\nR1 in out 1k\nC1 out 0 1u\n```", f"```spice\n{RC_LP}```"])
    net, res = design(Spec("lowpass", 1000), lambda p: next(answers))
    assert res.total > 0.95

def test_patent_db(tmp_path):
    db = PatentDB(str(tmp_path / "p.db"))
    db.add([{"patent_id": "1", "patent_title": "Active filter", "patent_abstract": "op amp lowpass", "patent_date": "2020"}])
    assert db.search("lowpass")[0]["patent_id"] == "1"
