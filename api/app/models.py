"""Pydantic mirror of CONTRACT.md. Same names, same shapes as web/lib/types.ts.

Additive changes only after the contract freeze.
"""
from typing import Literal

from pydantic import BaseModel

VariantStyle = Literal["lyric", "punch", "pov"]
JobStatus = Literal["queued", "running", "done", "failed"]
ErrorCode = Literal["BAD_AUDIO", "TOO_LARGE", "NOT_FOUND", "NOT_READY", "PIPELINE_FAILED"]


class Hook(BaseModel):
    hook_id: str          # "h1" | "h2" | "h3", h1 = best
    start_sec: float
    end_sec: float        # end_sec - start_sec in [8, 15]
    score: int            # 0-100
    label: str            # "Refren" | "Drop" | "Vers puternic"
    reason: str           # one sentence, Romanian


class Track(BaseModel):
    track_id: str
    title: str
    duration_sec: float
    bpm: float
    audio_url: str
    waveform: list[float]  # exactly 400 values in [0, 1]
    hooks: list[Hook]      # exactly 3, sorted by score desc


class ScoreBreakdown(BaseModel):
    hook: int         # max 30
    length: int       # max 25
    cut_density: int  # max 25
    caption: int      # max 20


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


class Job(BaseModel):
    job_id: str
    track_id: str
    status: JobStatus
    progress: float   # 0-1
    done: int
    total: int
    variants: list[Variant]
    error: str | None


class Summary(BaseModel):
    variants_generated: int
    best_score: int
    avg_score: float
    generation_sec: float
    manual_hours_saved: float


class Results(BaseModel):
    track_id: str
    winner_variant_id: str
    variants: list[Variant]  # all, sorted by score desc
    summary: Summary
    explanation: str


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str


class ApiError(BaseModel):
    error: ErrorBody
