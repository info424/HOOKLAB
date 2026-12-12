"""Pydantic mirror of CONTRACT.md. Same names, same shapes as web/lib/types.ts.

Additive changes only after the contract freeze.
"""
from typing import Literal

from pydantic import BaseModel

VariantStyle = Literal["lyric", "punch", "pov"]
JobStatus = Literal["queued", "running", "done", "failed"]
ErrorCode = Literal["BAD_AUDIO", "TOO_LARGE", "NOT_FOUND", "NOT_READY", "PIPELINE_FAILED",
                    "BAD_VIDEO", "BAD_CSV",  # v2
                    "BAD_INPUT"]             # Wrapped


class Hook(BaseModel):
    hook_id: str          # "h1" | "h2" | "h3", h1 = best
    start_sec: float
    end_sec: float        # end_sec - start_sec in [8, 15]
    score: int            # 0-100
    label: str            # "Refren" | "Drop" | "Vers puternic"
    reason: str           # one sentence, Romanian


# --- v2: user video (optional on Track) ---
class SegmentBreakdown(BaseModel):
    motion: int   # max 35
    change: int   # max 25
    quality: int  # max 20
    opening: int  # max 20


class VideoSegment(BaseModel):
    segment_id: str   # "v1" | "v2" | "v3", pairs with h1/h2/h3
    start_sec: float
    end_sec: float    # length in [5, 15]
    score: int        # == sum(breakdown)
    label: str
    reason: str
    breakdown: SegmentBreakdown


class TrackVideo(BaseModel):
    video_url: str
    duration_sec: float
    filmstrip_url: str
    filmstrip_frames: int
    activity: list[float]         # exactly 400 values in [0, 1]
    segments: list[VideoSegment]  # exactly 3, always ordered v1, v2, v3 (stable ids; v1 = best at proposal,
                                  # never re-sorted after a user edit, so v1 stays paired with h1)


class Track(BaseModel):
    track_id: str
    title: str
    duration_sec: float
    bpm: float
    audio_url: str
    waveform: list[float]  # exactly 400 values in [0, 1]
    hooks: list[Hook]      # exactly 3, sorted by score desc
    video: TrackVideo | None = None  # v2


class ScoreBreakdown(BaseModel):
    hook: int         # max 30
    length: int       # max 25
    cut_density: int  # max 25
    caption: int      # max 20


# --- v2: caption rubric ---
CaptionKey = Literal["curiosity", "emotion", "address", "brevity", "fit"]
Evidence = Literal["indirect", "weak", "assumption"]


class CaptionCriterion(BaseModel):
    key: CaptionKey
    label: str
    points: int
    max: int          # default 6/4/3/4/3, sums to 20 under any model
    evidence: Evidence


class CaptionAnalysis(BaseModel):
    criteria: list[CaptionCriterion]  # sum(points) == score_breakdown.caption
    reason: str
    source: Literal["ai", "rules"]
    edited: bool


class Variant(BaseModel):
    variant_id: str   # "h1-punch"
    hook_id: str
    style: VariantStyle
    video_url: str
    thumb_url: str
    duration_sec: float
    caption: str
    post_text: str
    hashtags: list[str]  # no "#", max 5
    score: int           # == sum(score_breakdown)
    score_breakdown: ScoreBreakdown
    reason: str
    caption_analysis: CaptionAnalysis | None = None  # v2
    score_default: int | None = None                 # v2: score under the default model
    video_segment_id: str | None = None              # v2


class Job(BaseModel):
    job_id: str
    track_id: str
    status: JobStatus
    progress: float   # 0-1
    done: int
    total: int
    variants: list[Variant]
    error: str | None
    wrapped_id: str | None = None  # Wrapped jobs only


class Summary(BaseModel):
    variants_generated: int
    best_score: int
    avg_score: float
    generation_sec: float
    manual_hours_saved: float


class ModelInfo(BaseModel):  # v2
    kind: Literal["default", "adapted"]
    n_videos: int
    confidence: float  # 0-1, n / (n + 10)
    changes: list[str]
    sample: bool


class Results(BaseModel):
    track_id: str
    winner_variant_id: str
    variants: list[Variant]  # all, sorted by score desc
    summary: Summary
    explanation: str
    model: ModelInfo | None = None  # v2


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str


class ApiError(BaseModel):
    error: ErrorBody


# --- Beach Please Wrapped (CONTRACT.md "Beach Please Wrapped") ---
class FestivalSet(BaseModel):
    set_id: str
    day: str
    stage: str
    artist: str        # text only, never artist images
    start: str         # "23:30"
    end: str           # "01:00" (may run past midnight)
    duration_min: int


class Lineup(BaseModel):
    festival: str
    edition: str
    sets: list[FestivalSet]


class WrappedRequest(BaseModel):
    nickname: str
    set_ids: list[str]
    track_id: str = "demo"
    hook_id: str | None = None


class WrappedStats(BaseModel):
    sets_seen: int
    nights: int
    minutes_live: int
    top_stage: str
    latest_end: str
    top_day: str


class WrappedSlide(BaseModel):
    kind: Literal["count", "hours", "stage", "persona"]
    big: str
    line: str
    color: str


class WrappedPersona(BaseModel):
    name: str
    line: str


class WrappedHook(BaseModel):
    track_id: str
    hook_id: str
    start_sec: float
    end_sec: float


class Wrapped(BaseModel):
    wrapped_id: str
    nickname: str
    stats: WrappedStats
    persona: WrappedPersona
    slides: list[WrappedSlide]   # exactly 4
    video_url: str
    thumb_url: str
    duration_sec: float
    share_text: str
    hashtags: list[str]          # no "#", max 5
    hook: WrappedHook
    ai_label: str
