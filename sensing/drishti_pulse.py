"""Drishti Pulse: lightweight rPPG and facial kinematics primitives.

The module is intentionally dependency-light and can run headless. It accepts a
sequence of OpenCV BGR frames, extracts green-channel signals from stable
forehead/cheek regions, filters the signal, and estimates pulse and stability
metrics. It is a screening prototype, not a clinical device.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable, Sequence

import cv2
import numpy as np
from scipy import signal


@dataclass
class DrishtiMetrics:
    bpm: float
    hrv_sdnn_ms: float
    hrv_rmssd_ms: float
    hrv_trend: str
    asymmetry_stability: float
    micro_tremor_stability: float
    signal_quality: float
    sample_count: int
    fps: float
    disclaimer: str = "Screening estimate only; not a medical diagnosis."

    def to_dict(self) -> dict:
        return asdict(self)


def _roi_slice(frame: np.ndarray, kind: str) -> np.ndarray:
    """Return a conservative central forehead or cheek ROI.

    A production version can swap this for a face mesh detector. The fixed
    relative regions keep the headless pipeline deterministic and privacy-local.
    """
    height, width = frame.shape[:2]
    x0, x1 = int(width * 0.25), int(width * 0.75)
    if kind == "forehead":
        y0, y1 = int(height * 0.17), int(height * 0.38)
    elif kind == "left_cheek":
        x0, x1 = int(width * 0.17), int(width * 0.43)
        y0, y1 = int(height * 0.42), int(height * 0.68)
    else:
        x0, x1 = int(width * 0.57), int(width * 0.83)
        y0, y1 = int(height * 0.42), int(height * 0.68)
    return frame[y0:y1, x0:x1]


def extract_roi_green(frame: np.ndarray, kind: str = "forehead") -> float:
    """Extract average green-channel intensity from a stable facial ROI."""
    if frame is None or frame.ndim != 3 or frame.shape[2] < 3:
        raise ValueError("Expected a color frame with shape (height, width, 3)")
    roi = _roi_slice(frame, kind)
    if roi.size == 0:
        return 0.0
    # OpenCV stores BGR, so index 1 is the green channel.
    return float(np.mean(roi[:, :, 1]))


def extract_signals(frames: Sequence[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Return forehead and bilateral cheek green-channel traces."""
    forehead, cheeks = [], []
    for frame in frames:
        forehead.append(extract_roi_green(frame, "forehead"))
        cheeks.append((extract_roi_green(frame, "left_cheek") + extract_roi_green(frame, "right_cheek")) / 2.0)
    return np.asarray(forehead, dtype=np.float64), np.asarray(cheeks, dtype=np.float64)


def bandpass_filter(values: Iterable[float], fps: float, low_hz: float = 0.7, high_hz: float = 4.0) -> np.ndarray:
    """Bandpass a trace in the requested human pulse range."""
    values = np.asarray(list(values), dtype=np.float64)
    if values.size < 4:
        return values - np.mean(values) if values.size else values
    nyquist = max(fps / 2.0, high_hz + 0.1)
    high = min(high_hz / nyquist, 0.99)
    low = max(low_hz / nyquist, 0.001)
    if low >= high:
        return values - np.mean(values)
    sos = signal.butter(3, [low, high], btype="bandpass", output="sos")
    centered = values - np.mean(values)
    try:
        return signal.sosfiltfilt(sos, centered)
    except ValueError:
        return signal.sosfilt(sos, centered)


def fft_peak_bpm(trace: Iterable[float], fps: float) -> tuple[float, float]:
    """Find the dominant band-limited FFT peak and return (BPM, quality)."""
    x = np.asarray(list(trace), dtype=np.float64)
    if x.size < 8 or fps <= 0:
        return 0.0, 0.0
    filtered = bandpass_filter(x, fps)
    window = np.hanning(filtered.size)
    spectrum = np.abs(np.fft.rfft(filtered * window))
    freqs = np.fft.rfftfreq(filtered.size, d=1.0 / fps)
    band = (freqs >= 0.7) & (freqs <= 4.0)
    if not np.any(band):
        return 0.0, 0.0
    band_spectrum = spectrum[band]
    peak_index = int(np.argmax(band_spectrum))
    peak_freq = float(freqs[band][peak_index])
    peak = float(band_spectrum[peak_index])
    quality = float(np.clip(peak / (np.mean(band_spectrum) * 8.0 + 1e-9), 0.0, 1.0))
    return peak_freq * 60.0, quality


def _hrv_metrics(trace: np.ndarray, fps: float) -> tuple[float, float, str]:
    filtered = bandpass_filter(trace, fps)
    if filtered.size < 12:
        return 0.0, 0.0, "insufficient samples"
    distance = max(1, int(fps * 0.32))
    prominence = max(float(np.std(filtered) * 0.25), 1e-6)
    peaks, _ = signal.find_peaks(filtered, distance=distance, prominence=prominence)
    intervals = np.diff(peaks) / max(fps, 1e-6) * 1000.0
    if intervals.size < 2:
        return 0.0, 0.0, "stable"
    sdnn = float(np.std(intervals, ddof=1)) if intervals.size > 1 else 0.0
    rmssd = float(np.sqrt(np.mean(np.diff(intervals) ** 2))) if intervals.size > 1 else 0.0
    if intervals.size >= 4:
        first, last = float(np.mean(intervals[: intervals.size // 2])), float(np.mean(intervals[intervals.size // 2 :]))
        delta = last - first
        trend = "rising variability" if delta > 12 else "settling variability" if delta < -12 else "stable"
    else:
        trend = "stable"
    return sdnn, rmssd, trend


def _stability_scores(forehead: np.ndarray, cheeks: np.ndarray) -> tuple[float, float]:
    if forehead.size < 2 or cheeks.size < 2:
        return 0.0, 0.0
    # Asymmetry is the normalized divergence between cheek and forehead traces.
    asymmetry = np.std((cheeks - np.mean(cheeks)) - (forehead - np.mean(forehead))) / (np.std(forehead) + 1e-6)
    asymmetry_stability = float(np.clip(100.0 - asymmetry * 28.0, 0.0, 100.0))
    motion = np.diff(forehead)
    tremor = np.std(motion) / (np.std(forehead) + 1e-6)
    micro_tremor = float(np.clip(100.0 - tremor * 70.0, 0.0, 100.0))
    return asymmetry_stability, micro_tremor


def analyze_frames(frames: Sequence[np.ndarray], fps: float = 30.0) -> DrishtiMetrics:
    """Analyze a frame sequence and return pulse, HRV, and stability metrics."""
    if not frames:
        raise ValueError("At least one frame is required")
    forehead, cheeks = extract_signals(frames)
    bpm, quality = fft_peak_bpm(forehead, fps)
    sdnn, rmssd, trend = _hrv_metrics(forehead, fps)
    asymmetry, tremor = _stability_scores(forehead, cheeks)
    return DrishtiMetrics(
        bpm=round(bpm, 2),
        hrv_sdnn_ms=round(sdnn, 2),
        hrv_rmssd_ms=round(rmssd, 2),
        hrv_trend=trend,
        asymmetry_stability=round(asymmetry, 2),
        micro_tremor_stability=round(tremor, 2),
        signal_quality=round(quality, 3),
        sample_count=len(frames),
        fps=float(fps),
    )


def generate_synthetic_video(duration_s: float = 10.0, fps: float = 30.0, bpm: float = 72.0, seed: int = 7) -> list[np.ndarray]:
    """Generate deterministic BGR frames with a pulse embedded in facial ROIs."""
    rng = np.random.default_rng(seed)
    count = max(8, int(duration_s * fps))
    frames: list[np.ndarray] = []
    t = np.arange(count, dtype=np.float64) / fps
    pulse = np.sin(2 * np.pi * (bpm / 60.0) * t) + 0.11 * np.sin(2 * np.pi * 2.0 * (bpm / 60.0) * t)
    for index, value in enumerate(pulse):
        frame = np.zeros((160, 120, 3), dtype=np.uint8)
        frame[:, :, :] = (34, 28, 24)
        # A simple face-shaped field makes the ROIs visually plausible.
        cv2.ellipse(frame, (60, 78), (42, 62), 0, 0, 360, (68, 78, 84), -1)
        signal_value = int(np.clip(92 + 30 * value + rng.normal(0, 1.2), 0, 255))
        frame[27:60, 30:90, 1] = signal_value
        frame[68:108, 21:51, 1] = np.clip(signal_value + 1, 0, 255)
        frame[68:108, 69:99, 1] = np.clip(signal_value - 2, 0, 255)
        # The slow translation is intentionally tiny: it exercises stability metrics.
        if index % 11 == 0:
            frame = np.roll(frame, 1, axis=1)
        frames.append(frame)
    return frames


def analyze_video_file(path: str, fps: float | None = None, max_frames: int = 600) -> DrishtiMetrics:
    capture = cv2.VideoCapture(path)
    if not capture.isOpened():
        raise ValueError(f"Unable to open video: {path}")
    actual_fps = float(fps or capture.get(cv2.CAP_PROP_FPS) or 30.0)
    frames: list[np.ndarray] = []
    try:
        while len(frames) < max_frames:
            ok, frame = capture.read()
            if not ok:
                break
            frames.append(frame)
    finally:
        capture.release()
    if not frames:
        raise ValueError("Video contained no readable frames")
    return analyze_frames(frames, actual_fps)


if __name__ == "__main__":
    print(analyze_frames(generate_synthetic_video()).to_dict())
