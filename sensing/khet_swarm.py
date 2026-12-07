"""Khet Swarm: offline crop-pest audio feature extraction and advisories."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import signal
from scipy.fftpack import dct

from datasets.aikosh_adapter import KCCDatasetSlice, load_kcc_slice

try:  # librosa is used when available; scipy fallback keeps edge demos resilient.
    import librosa
except Exception:  # pragma: no cover - environment-specific fallback
    librosa = None


@dataclass
class KhetPrediction:
    label: str
    pest_probability: float
    confidence: float
    spectral_centroid_hz: float
    mfcc_energy: float
    advisory: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "pest_probability": round(self.pest_probability, 3),
            "confidence": round(self.confidence, 3),
            "spectral_centroid_hz": round(self.spectral_centroid_hz, 2),
            "mfcc_energy": round(self.mfcc_energy, 3),
            "advisory": self.advisory,
        }


ADVISORIES = {
    "pest": {
        "en": "Inspect the lower leaves and stem joints today. Use an integrated pest-management step first: isolate the affected patch, remove visible larvae, and follow your local Krishi Vigyan Kendra guidance before applying any spray.",
        "hi": "आज निचली पत्तियों और तने की गांठों की जाँच करें। पहले समेकित कीट प्रबंधन अपनाएँ: प्रभावित हिस्से को अलग करें, दिखने वाले लार्वा हटाएँ और छिड़काव से पहले स्थानीय कृषि विज्ञान केंद्र की सलाह लें।",
    },
    "clear": {
        "en": "No strong wingbeat or chewing anomaly was detected in this sample. Continue a weekly crop walk and keep a short baseline recording for comparison.",
        "hi": "इस नमूने में पंखों की ध्वनि या चबाने की स्पष्ट असामान्यता नहीं मिली। साप्ताहिक खेत निरीक्षण जारी रखें और तुलना के लिए सामान्य ध्वनि रिकॉर्ड रखें।",
    },
    "uncertain": {
        "en": "The signal is uncertain. Record 10–15 seconds closer to the crop canopy, away from wind and machinery, then compare against a clean baseline.",
        "hi": "संकेत अनिश्चित है। हवा और मशीनों से दूर फसल की छतरी के पास 10–15 सेकंड रिकॉर्ड करें और सामान्य नमूने से तुलना करें।",
    },
}


def _pre_emphasis(y: np.ndarray) -> np.ndarray:
    return np.append(y[0], y[1:] - 0.97 * y[:-1]) if y.size else y


def _fallback_mfcc(y: np.ndarray, sr: int, n_mfcc: int = 13) -> np.ndarray:
    _, _, zxx = signal.stft(y, fs=sr, nperseg=512, noverlap=384)
    power = np.abs(zxx) ** 2 + 1e-10
    log_power = np.log(power)
    coefficients = dct(log_power, type=2, axis=0, norm="ortho")
    return coefficients[:n_mfcc]


def extract_features(y: np.ndarray, sr: int = 16000) -> dict[str, np.ndarray | float]:
    """Extract MFCC, centroid, RMS and zero-crossing features."""
    y = np.asarray(y, dtype=np.float32).flatten()
    if y.size == 0:
        raise ValueError("Audio sample is empty")
    y = y / (np.max(np.abs(y)) + 1e-8)
    if librosa is not None:
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, n_fft=512, hop_length=128)
        centroid = librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=512, hop_length=128)[0]
        rms = librosa.feature.rms(y=y, frame_length=512, hop_length=128)[0]
        zcr = librosa.feature.zero_crossing_rate(y, frame_length=512, hop_length=128)[0]
    else:
        mfcc = _fallback_mfcc(_pre_emphasis(y), sr)
        _, _, zxx = signal.stft(y, fs=sr, nperseg=512, noverlap=384)
        magnitude = np.abs(zxx) + 1e-8
        freqs = np.linspace(0, sr / 2, magnitude.shape[0])[:, None]
        centroid = (freqs * magnitude).sum(axis=0) / magnitude.sum(axis=0)
        rms = np.sqrt(np.mean(magnitude**2, axis=0))
        zcr = np.mean(np.diff(np.signbit(y)) != 0) * np.ones_like(centroid)
    return {
        "mfcc": mfcc.astype(np.float32),
        "spectral_centroid_hz": float(np.mean(centroid)),
        "centroid_std_hz": float(np.std(centroid)),
        "rms": float(np.mean(rms)),
        "zcr": float(np.mean(zcr)),
    }


class CompactPestClassifier:
    """A tiny deterministic NumPy classifier for edge demonstration.

    The score is a 2-layer sigmoid network over normalized acoustic statistics.
    Replace the weights with a calibrated AIKosh-trained checkpoint in production.
    """

    def __init__(self) -> None:
        self.w1 = np.array([[1.1, -0.4, 0.8, 0.6], [-0.3, 0.9, 0.4, -0.2], [0.5, 0.4, -0.8, 0.7]], dtype=np.float32)
        self.b1 = np.array([-0.15, -0.35, 0.1], dtype=np.float32)
        self.w2 = np.array([0.8, 0.9, 0.7], dtype=np.float32)
        self.b2 = -0.55

    @staticmethod
    def _sigmoid(value: np.ndarray | float) -> np.ndarray | float:
        return 1.0 / (1.0 + np.exp(-np.clip(value, -30, 30)))

    def predict_proba(self, features: dict[str, Any]) -> float:
        centroid = np.clip(float(features["spectral_centroid_hz"]) / 5000.0, 0, 1)
        spread = np.clip(float(features["centroid_std_hz"]) / 2500.0, 0, 1)
        energy = np.clip(float(features["rms"]) * 4.0, 0, 1)
        zcr = np.clip(float(features["zcr"]) * 3.0, 0, 1)
        x = np.array([centroid, spread, energy, zcr], dtype=np.float32)
        hidden = np.tanh(self.w1 @ x + self.b1)
        return float(self._sigmoid(self.w2 @ hidden + self.b2))

    def predict(self, features: dict[str, Any], crop: str = "wheat") -> KhetPrediction:
        probability = self.predict_proba(features)
        if probability >= 0.52:
            label, advisory = "pest anomaly", ADVISORIES["pest"]
        elif probability <= 0.38:
            label, advisory = "clear baseline", ADVISORIES["clear"]
        else:
            label, advisory = "uncertain signal", ADVISORIES["uncertain"]
        confidence = max(probability, 1.0 - probability)
        return KhetPrediction(label, probability, confidence, float(features["spectral_centroid_hz"]), float(np.mean(np.abs(features["mfcc"]))), advisory)


def analyze_audio(y: np.ndarray, sr: int = 16000, crop: str = "wheat") -> KhetPrediction:
    features = extract_features(y, sr)
    prediction = CompactPestClassifier().predict(features, crop=crop)
    prediction.advisory = advisory_for_crop(crop, "en", prediction.label)
    return prediction


def generate_synthetic_audio(duration_s: float = 3.0, sr: int = 16000, pest: bool = True, seed: int = 5) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(int(duration_s * sr), dtype=np.float32) / sr
    base = 0.06 * np.sin(2 * np.pi * 180 * t)
    if pest:
        wingbeat = 0.32 * np.sin(2 * np.pi * 2450 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 14 * t))
        chew = 0.18 * np.sin(2 * np.pi * 870 * t) * (np.sin(2 * np.pi * 5 * t) > 0)
        return (base + wingbeat + chew + 0.01 * rng.normal(size=t.size)).astype(np.float32)
    return (base + 0.01 * rng.normal(size=t.size)).astype(np.float32)


def _kcc_advisory(crop: str, language: str, label: str, kcc_slice: KCCDatasetSlice) -> dict[str, str] | None:
    crop_tokens = {token for token in crop.lower().split() if len(token) > 2}
    pest_terms = ("pest", "borer", "rust", "कीट", "रोग", "कीड़ा")
    candidates = []
    for record in kcc_slice.records:
        haystack = f"{record.crop} {record.query} {record.answer}".lower()
        crop_match = not crop_tokens or any(token in haystack for token in crop_tokens)
        pest_match = "pest" in label and any(term in haystack for term in pest_terms)
        if crop_match and (pest_match or "clear" not in label):
            candidates.append(record)
    if not candidates:
        return None
    candidates.sort(key=lambda record: (0 if record.language == language else 1, record.district.lower(), record.record_id))
    chosen = candidates[0]
    return {
        "crop": crop,
        "language": language,
        "message": chosen.answer,
        "source": "AIKosh KCC" if kcc_slice.source == "aikosh" else "KCC-shaped synthetic smoke fallback",
        "district": chosen.district,
        "query": chosen.query,
    }


def advisory_for_crop(crop: str, language: str = "en", label: str = "pest anomaly", kcc_slice: KCCDatasetSlice | None = None) -> dict[str, str]:
    key = "pest" if "pest" in label else "clear" if "clear" in label else "uncertain"
    kcc_advisory = _kcc_advisory(crop, language, label, kcc_slice or load_kcc_slice(limit=64, download=False))
    if kcc_advisory:
        return kcc_advisory
    text = ADVISORIES[key].get(language, ADVISORIES[key]["en"])
    return {"crop": crop, "language": language, "message": text, "source": "built-in offline advisory"}


if __name__ == "__main__":
    print(analyze_audio(generate_synthetic_audio()).to_dict())
