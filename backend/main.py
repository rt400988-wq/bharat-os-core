"""BHARAT-OS FastAPI edge gateway."""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from action.sarkar_os import match_schemes, redact_pii, score_transcript
from sensing.drishti_pulse import analyze_frames, generate_synthetic_video
from sensing.khet_swarm import analyze_audio, advisory_for_crop, generate_synthetic_audio


ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIST = ROOT / "frontend" / "dist"
REPORT_JSON = ROOT / "benchmarks" / "results" / "report.json"

app = FastAPI(title="BHARAT-OS Core", version="0.1.0", docs_url="/api/docs")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class DrishtiRequest(BaseModel):
    frames: list[str] = Field(default_factory=list, description="Base64 image data URLs")
    fps: float = 30.0


class KhetRequest(BaseModel):
    audio_base64: str | None = None
    sample: bool = True
    crop: str = "wheat"
    language: str = "en"
    sample_pest: bool = True


class RedactRequest(BaseModel):
    text: str


class EligibilityRequest(BaseModel):
    profile: dict[str, Any]


class RiskRequest(BaseModel):
    transcript: str


def _decode_frame(data_url: str) -> np.ndarray:
    try:
        encoded = data_url.split(",", 1)[-1]
        raw = base64.b64decode(encoded)
        frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("not an image")
        return frame
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid frame data: {exc}") from exc


def _decode_audio(data: str) -> tuple[np.ndarray, int]:
    try:
        import soundfile as sf
        encoded = data.split(",", 1)[-1]
        raw = base64.b64decode(encoded)
        samples, sr = sf.read(io.BytesIO(raw), dtype="float32")
        if samples.ndim > 1:
            samples = np.mean(samples, axis=1)
        return np.asarray(samples), int(sr)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid WAV data: {exc}") from exc


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "bharat-os-core", "local_processing": True, "modules": ["drishti", "khet", "sarkar"]}


@app.get("/api/drishti/sample")
def drishti_sample() -> dict[str, Any]:
    frames = generate_synthetic_video(duration_s=8.0, fps=30.0, bpm=72.0)
    return {"mode": "synthetic", "metrics": analyze_frames(frames, 30.0).to_dict(), "note": "Synthetic headless frame sequence; screening estimate only."}


@app.post("/api/drishti/analyze")
def drishti_analyze(payload: DrishtiRequest) -> dict[str, Any]:
    if not payload.frames:
        frames = generate_synthetic_video(duration_s=8.0, fps=payload.fps, bpm=72.0)
        mode = "synthetic"
    else:
        frames = [_decode_frame(item) for item in payload.frames[-180:]]
        mode = "live-camera"
    return {"mode": mode, "metrics": analyze_frames(frames, payload.fps).to_dict()}


@app.post("/api/khet/analyze")
def khet_analyze(payload: KhetRequest) -> dict[str, Any]:
    if payload.audio_base64:
        samples, sr = _decode_audio(payload.audio_base64)
        mode = "live-microphone"
    else:
        samples, sr = generate_synthetic_audio(pest=payload.sample_pest), 16000
        mode = "synthetic"
    prediction = analyze_audio(samples, sr, payload.crop)
    result = prediction.to_dict()
    result["mode"] = mode
    result["advisory"] = advisory_for_crop(payload.crop, payload.language, prediction.label)
    return result


@app.post("/api/khet/features")
def khet_features(payload: dict[str, float]) -> dict[str, Any]:
    # Browser microphone mode can send low-bandwidth aggregate features without
    # uploading raw audio. This keeps the live path privacy-preserving.
    from sensing.khet_swarm import CompactPestClassifier
    features = {"spectral_centroid_hz": payload.get("spectral_centroid_hz", 0), "centroid_std_hz": payload.get("centroid_std_hz", 0), "rms": payload.get("rms", 0), "zcr": payload.get("zcr", 0), "mfcc": np.zeros((13, 1))}
    classifier = CompactPestClassifier()
    probability = classifier.predict_proba(features)
    return {"mode": "live-microphone", "label": "pest anomaly" if probability >= 0.52 else "clear baseline" if probability <= 0.38 else "uncertain signal", "pest_probability": round(probability, 3), "local_only": True}


@app.post("/api/sarkar/redact")
def sarkar_redact(payload: RedactRequest) -> dict[str, Any]:
    return redact_pii(payload.text).to_dict()


@app.post("/api/sarkar/eligibility")
def sarkar_eligibility(payload: EligibilityRequest) -> dict[str, Any]:
    return {"profile_stayed_local": True, "matches": match_schemes(payload.profile)}


@app.post("/api/sarkar/risk")
def sarkar_risk(payload: RiskRequest) -> dict[str, Any]:
    return score_transcript(payload.transcript)


@app.get("/api/benchmarks/report")
def benchmark_report() -> dict[str, Any]:
    if REPORT_JSON.exists():
        return json.loads(REPORT_JSON.read_text())
    return {"status": "not_generated", "message": "Run `python benchmarks/evaluate.py` to generate the local report."}


if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")


@app.get("/{full_path:path}")
def serve_frontend(full_path: str = ""):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")
    requested_file = FRONTEND_DIST / full_path
    if full_path and requested_file.is_file():
        return FileResponse(requested_file)
    index = FRONTEND_DIST / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"service": "bharat-os-core", "message": "Build the frontend with `npm run build`."}
