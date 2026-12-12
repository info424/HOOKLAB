import pytest

from app import scoring

MAX = {"hook": 30, "length": 25, "cut_density": 25, "caption": 20}


def check(total, b, reason):
    assert set(b) == set(MAX)
    for k, v in b.items():
        assert isinstance(v, int) and 0 <= v <= MAX[k], (k, v)
    assert isinstance(total, int) and total == sum(b.values()) and 0 <= total <= 100
    assert reason.startswith("Puncte forte: ") and reason.endswith(".")


def test_perfect_variant():
    total, b, reason = scoring.score({"score": 100}, 10, 10.0, "când refrenul ăsta intră la 2 noaptea")
    check(total, b, reason)
    assert b == MAX and total == 100
    assert reason == "Puncte forte: hook puternic din prima secundă și durată potrivită."


@pytest.mark.parametrize("hook,n_cuts,length,caption,offset", [
    ({"score": 0}, 0, 0, "", 0.0),
    ({"score": 100}, 0, 10, "", 0.0),
    ({"score": 50}, 30, 3.0, "un doi", 2.5),
    ({"score": 140}, 5, 60.0, " ".join(["cuvânt"] * 20), 0.0),
    ({"score": -5}, 3, -1.0, "trei cuvinte aici", 0.0),
    ({}, 9, 9.0, "patru cuvinte sunt aici", 0.0),
])
def test_bounds_and_sum(hook, n_cuts, length, caption, offset):
    check(*scoring.score(hook, n_cuts, length, caption, hook_offset=offset))


def test_length_zero_does_not_divide_by_zero():
    total, b, _ = scoring.score({"score": 80}, 5, 0, "trei cuvinte aici")
    assert b["length"] == 4 and b["cut_density"] == 15   # 25-3*7, density 0 -> 25-20*0.5


def test_no_cuts():
    _, b, _ = scoring.score({"score": 80}, 0, 10.0, "trei cuvinte aici")
    assert b["cut_density"] == 15


def test_caption_points():
    s = lambda c: scoring.score({"score": 80}, 10, 10.0, c)[1]["caption"]
    assert s("") == 0 and s("   ") == 0
    assert s("unu doi") == 12
    assert s("unu doi trei") == 20
    assert s(" ".join(["x"] * 8)) == 20
    assert s(" ".join(["x"] * 12)) == 12
    assert s(" ".join(["x"] * 13)) == 5


def test_hook_offset_halves_hook_points_and_changes_wording():
    _, b0, _ = scoring.score({"score": 90}, 10, 10.0, "trei cuvinte aici", hook_offset=1.0)
    _, b1, r1 = scoring.score({"score": 90}, 10, 10.0, "trei cuvinte aici", hook_offset=1.5)
    assert b0["hook"] == 27 and b1["hook"] == 14
    assert "prima secundă" not in r1


def test_reason_names_two_strongest_by_share_of_max():
    # cut_density 25/25 and caption 20/20 are full; hook 15/30 and length 13/25 are weaker
    _, b, reason = scoring.score({"score": 50}, 3, 3.0, "trei cuvinte aici")
    assert b == {"hook": 15, "length": 13, "cut_density": 25, "caption": 20}
    assert reason == "Puncte forte: tăieturi pe ritm și text scurt."


def v(vid, score, br=None):
    return {"variant_id": vid, "score": score,
            "score_breakdown": br or {"hook": 27, "length": 25, "cut_density": 21, "caption": 15}}


def test_explain_with_others():
    text = scoring.explain(v("h1-punch", 88), [v("h2-pov", 79), v("h3-lyric", 60)])
    assert text.startswith("Varianta h1-punch a câștigat cu 88 de puncte, cu 9 puncte peste următoarea.")
    assert "Hook 27/30, durată 25/25, ritm de tăiere 21/25, text 15/20." in text
    assert text.endswith("Asta e varianta pe care o postezi prima.")
    assert text.count(".") == 3


def test_explain_single_variant_and_tie():
    single = scoring.explain(v("h1-punch", 88), [])
    assert "singura variantă" in single and "peste" not in single
    tie = scoring.explain(v("h1-punch", 70), [v("h2-pov", 70)])
    assert "La același scor cu h2-pov" in tie and "hook-ul mai puternic" in tie
    same_hook = scoring.explain(v("h1-punch", 70), [v("h1-pov", 70)])
    assert "stilul mai alert" in same_hook
    assert "egalitate" not in tie + same_hook
    one = scoring.explain(v("h1-punch", 70), [v("h2-pov", 69)])
    assert "cu 1 punct peste" in one


def test_points_wording():
    assert scoring._pts(0) == "0 puncte"
    assert scoring._pts(1) == "1 punct"
    assert scoring._pts(19) == "19 puncte"
    assert scoring._pts(20) == "20 de puncte"
    assert scoring._pts(100) == "100 de puncte"
