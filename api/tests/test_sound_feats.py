"""librosa numbers per hook (hooks.analyze -> hook["audio_feats"]) and their use in the caption scoring prompt."""
import json

from app import captions, rubric, store

FEATS = {"bpm": 152, "energy": 0.91, "onsets": 0.74, "repetition": 0.88, "energy_rise": 1.62}
HOOK = {"hook_id": "h1", "label": "Refren", "score": 90, "audio_feats": FEATS}


def fake_items(seen):
    def _items(prompt, schema=None, temperature=None, timeout=None):
        seen.append(prompt)
        n = len(json.loads(prompt.split("Texte: ", 1)[1]))
        return [{"index": i, **{k: 1 for k in rubric.KEYS}, "reason": "ok"} for i in range(n)]
    return _items


def test_prompt_carries_sound_numbers_only_when_present(monkeypatch):
    seen = []
    monkeypatch.setattr(captions, "_gemini_items", fake_items(seen))
    got = captions._gemini_scores([("Când intră refrenul", HOOK), ("Alt text", {"label": "Drop"})])
    assert set(got) == {0, 1}
    lines = json.loads(seen[0].split("Texte: ", 1)[1])
    assert lines[0]["sunet"] == {"bpm": 152, "energie": 0.91, "lovituri": 0.74, "repetare": 0.88, "crestere": 1.62}
    assert "sunet" not in lines[1]
    assert "doar la criteriul fit" in seen[0]
    captions._gemini_scores([("Alt text", {"label": "Drop"}), ("Fără hook", None)])
    assert "sunet" not in seen[1]          # no numbers anywhere -> the prompt is the old one


def test_bad_feats_are_ignored():
    assert captions._sound({"audio_feats": {"bpm": "x"}}) is None
    assert captions._sound({"audio_feats": None}) is None
    assert captions._sound(None) is None


def test_cache_key_depends_on_sound():
    plain = {"label": "Refren"}
    other = dict(HOOK, audio_feats=dict(FEATS, energy=0.2))
    keys = {captions._cache_key("Același text", h) for h in (plain, HOOK, other)}
    assert len(keys) == 3
    assert captions._cache_key("Același text", HOOK) == captions._cache_key("același  TEXT", dict(HOOK))


def test_feats_never_leave_the_api():
    out = store.with_urls({"hooks": [HOOK], "variants": [{"facts": {}, "hook": HOOK}]})
    assert "audio_feats" not in json.dumps(out)


def test_analyze_adds_feats(tmp_path):
    import numpy as np
    import soundfile as sf
    from app import hooks
    sr, dur = 22050, 40
    t = np.arange(sr * dur) / sr
    y = 0.2 * np.sin(2 * np.pi * 220 * t)
    y[sr * 20:sr * 32] += 0.6 * np.sin(2 * np.pi * 440 * t[sr * 20:sr * 32]) * (np.sin(2 * np.pi * 2 * t[sr * 20:sr * 32]) > 0)
    wav = tmp_path / "t.wav"
    sf.write(wav, y.astype("float32"), sr)
    track = hooks.analyze(wav, "t_000001", "test")
    assert len(track["hooks"]) == 3
    for h in track["hooks"]:
        f = h["audio_feats"]
        assert set(f) == {"bpm", "energy", "onsets", "repetition", "energy_rise"}
        assert all(0.0 <= f[k] <= 1.0 for k in ("energy", "onsets", "repetition")) and 0 <= f["energy_rise"] <= 9.99
        assert captions._sound(h) is not None
