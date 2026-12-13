"""Generated captions are never cut in the middle of a phrase (captions._clean_caption)."""
import pytest

from app import captions


@pytest.mark.parametrize("text", [
    "Sună alarma și nu mai am scăpare",                       # 7 words
    "POV: ești blocat în trafic și asculți piesa",            # 8
    "POV: asculți piesa la maxim în căști pe stradă",         # 9: kept whole
    "Când ritmul e prea bun ca să te oprești acum",           # 10: kept whole
])
def test_up_to_ten_words_kept_whole(text):
    assert captions._clean_caption(text) == text


@pytest.mark.parametrize("text, want", [
    # the three cut-off captions seen on a live run, as the model wrote them (11+ words)
    ("Când vrei să fugi dar dai play din nou la piesa asta preferată", "Când vrei să fugi dar dai play"),
    ("POV: asculți piesa la maxim în căști pe stradă și nu auzi nimic", "POV: asculți piesa la maxim în căști"),
    ("Când ritmul e prea bun ca să te mai poți opri din dansat", "Când ritmul e prea bun"),
    # a punctuation break inside the first ten words wins over the word limit
    ("Refrenul ăsta rămâne, îl cânți toată ziua și toată noaptea la nesfârșit", "Refrenul ăsta rămâne"),
    ("Dă volumul tare! Vecinii or să te urască pentru asta în seara asta", "Dă volumul tare!"),
])
def test_long_text_is_shortened_at_a_natural_break(text, want):
    assert captions._clean_caption(text) == want


def test_shortened_text_never_ends_on_a_dangling_word():
    for text in ("unu doi trei patru cinci șase șapte pe la din cu de și",
                 "POV: mergi pe stradă și te gândești la ea când să nu mai fie",
                 "Eu când aud beat-ul și nu mai pot să mă abțin deloc azi"):
        out = captions._clean_caption(text)
        words = out.split()
        assert 3 <= len(words) <= captions.HARD_CAPTION_WORDS
        assert words[-1].lower().strip(",;:.!?") not in captions.DANGLING, out


def test_never_shorter_than_three_words():
    assert len(captions._clean_caption("pe la din cu de și în să te mă nu o un").split()) >= 3


def test_prompt_asks_for_a_complete_phrase(monkeypatch):
    seen = []
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(captions, "_gemini_items", lambda prompt, **kw: seen.append(prompt))
    track = {"title": "T", "bpm": 120, "hooks": [{"hook_id": "h1", "label": "Refren", "start_sec": 1.0}]}
    items = captions.make(track, ["h1"])            # None from the model -> templates
    assert len(items) == 3 and "frază completă" in seen[0] and "se numără ca un cuvânt" in seen[0]
