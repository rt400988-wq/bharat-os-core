# BHARAT-OS Core

**BHARAT-OS** is an edge-first Python + FastAPI + React/Tailwind prototype for low-bandwidth and offline-friendly rural India workflows. It brings three local signals into one judgeable console: camera-based health screening, crop bio-acoustic anomaly detection, and privacy-first governance safety actions.

> Prototype status: this repository demonstrates a complete local pipeline with deterministic synthetic smoke data. Drishti Pulse is not a medical device, and benchmark results are not population-level fairness claims.

## What is included

| Module | Local capability | Demo input | Output |
| --- | --- | --- | --- |
| **Drishti Pulse** | OpenCV frame ingestion, forehead/cheek green-channel ROI extraction, 0.7–4.0 Hz bandpass, FFT peak detection, HRV trend, asymmetry and micro-tremor stability | Synthetic BGR video or browser webcam frames | BPM, SDNN/RMSSD, signal quality, stability scores |
| **Khet Swarm** | MFCC + spectral centroid features using librosa with a SciPy fallback, compact NumPy classifier, bilingual crop advisory | Synthetic WAV-like sample, optional WAV upload, browser aggregate mic features | Pest probability, confidence, centroid, Hindi/English advisory |
| **Sarkar OS** | Local PII masker for Aadhaar/phone/bank/IFSC/PAN, Uttar Pradesh + central scheme rules, transcript scam/deepfake risk scoring | Text / profile JSON | Redacted text, scheme matches, risk band and next-step guidance |
| **Evaluation suite** | Latency, resident memory, `<2GB` check, synthetic confusion matrices | Deterministic smoke corpus | `report.json` and `report.md` |

## Architecture

```mermaid
flowchart LR
    U[User / hackathon judge] --> UI[React + Tailwind dashboard]
    UI -->|relative JSON API| API[FastAPI edge gateway]
    API --> D[Drishti Pulse\nOpenCV + NumPy/SciPy]
    API --> K[Khet Swarm\nlibrosa/SciPy + NumPy classifier]
    API --> S[Sarkar OS\nregex/entity masking + rules]
    D --> R[(Local metrics)]
    K --> R
    S --> R
    E[benchmarks/evaluate.py] --> D
    E --> K
    E --> S
    E --> O[JSON + Markdown report]
```

The dashboard and API are intentionally served by the same FastAPI process in the demo. That keeps the deployment edge-friendly: one container, one port, no required cloud database, and no external model API. Browser live mode is progressive enhancement. The webcam path sends compressed frames to the local API; the microphone path sends aggregate spectral features rather than raw audio.

### Request boundary and privacy path

```mermaid
sequenceDiagram
    participant Device as Device browser
    participant Local as Local FastAPI
    participant Module as Local module
    participant External as Future external API
    Device->>Local: sample / webcam frames / text
    Local->>Module: validate and process locally
    Module-->>Local: metrics, advisory, or risk
    Local-->>Device: JSON result
    Note over Local,External: Sarkar OS masks identifiers before any future handoff
    Local->>External: redacted payload only (integration hook)
```

## Repository layout

```text
bharat-os-core/
├── action/sarkar_os.py          # PII redaction, scheme matcher, scam risk
├── backend/main.py              # FastAPI routes and bundled static serving
├── benchmarks/evaluate.py       # latency, memory, confusion matrix report
├── datasets/aikosh_adapter.py   # metadata-only AIKosh manifest hook
├── frontend/src/App.jsx         # responsive dashboard and live modes
├── frontend/src/styles.css      # Civic Signal Console visual system
├── sensing/drishti_pulse.py     # rPPG + facial kinematics
├── sensing/khet_swarm.py        # acoustic features + classifier + advisories
├── tests/test_modules.py        # headless module tests
├── Dockerfile
├── Makefile
├── plan.md
└── TODO.md
```

## Quick start

### Local development

Python 3.12+, Node 20+, and a working C/C++ build environment for scientific wheels are recommended. The pinned dependencies are in `requirements.txt`.

```bash
git clone https://github.com/<owner>/bharat-os-core.git
cd bharat-os-core
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm install
npm run build
python -m uvicorn backend.main:app --host 127.0.0.1 --port 3000
```

Open `http://127.0.0.1:3000`. For frontend-only iteration, `npm run dev` starts Vite on port 5173; the API can be run separately with Uvicorn.

### Make targets

```bash
make install      # create .venv, install Python and Node packages
make frontend     # build frontend/dist
make test         # run pytest headlessly
make benchmark    # write benchmarks/results/report.json and report.md
make run          # build frontend and start FastAPI on port 3000
```

### Docker

```bash
docker build -t bharat-os-core .
docker run --rm -p 3000:3000 bharat-os-core
```

The container serves both the React bundle and `/api/*` from the FastAPI process. Set `PORT` at runtime if the host platform provides a different port.

## API surface

- `GET /api/health` — service status and local-processing declaration.
- `GET /api/drishti/sample` — deterministic synthetic video analysis.
- `POST /api/drishti/analyze` — `{ "frames": ["data:image/jpeg;base64,..."], "fps": 18 }`.
- `POST /api/khet/analyze` — synthetic mode by default; accepts a base64 WAV payload.
- `POST /api/khet/features` — low-bandwidth microphone aggregate feature path.
- `POST /api/sarkar/redact` — local masking of sensitive identifiers.
- `POST /api/sarkar/eligibility` — local structured scheme matching.
- `POST /api/sarkar/risk` — transcript risk scoring.
- `GET /api/benchmarks/report` — most recent benchmark JSON.
- `GET /api/docs` — FastAPI OpenAPI UI.

## AIKosh dataset integration hooks

The current demo uses `generate_synthetic_video()` and `generate_synthetic_audio()` so it can run headless in a hackathon or CI runner. The intended AIKosh integration boundary is deliberately small. `datasets/aikosh_adapter.py` provides a metadata-only CSV manifest reader that requires an explicit `consented=true` flag and exposes the recommended stratification keys; it never opens raw face, voice, or PII payloads.

1. **Drishti:** convert consented AIKosh video samples into OpenCV BGR frames and call `analyze_frames(frames, fps)`. Keep lighting, camera type, skin-tone strata, and motion metadata in the evaluation manifest.
2. **Khet:** convert labelled WAV/FLAC recordings into `(samples, sample_rate)` and call `extract_features(samples, sr)` or `analyze_audio(samples, sr, crop)`. Keep crop, pest class, microphone/device, wind, and machinery metadata.
3. **Sarkar:** map consented Hindi/English transcript rows into `score_transcript(text)` and keep the intended label taxonomy separate from the rule engine.
4. **Benchmarks:** extend `build_report()` with a manifest loader that emits one confusion matrix per crop, language, device, lighting bucket, and region. Do not aggregate away small or under-represented groups.

A production adapter should live outside the core modules, for example `datasets/aikosh_adapter.py`, and must never commit raw PII, faces, voices, or personally identifying metadata. Store only dataset IDs, consent status, label provenance, and reproducible split manifests.

## Evaluation and fairness

Run:

```bash
python benchmarks/evaluate.py
```

The command writes:

- `benchmarks/results/report.json` — machine-readable latency, memory, sample metrics, and confusion matrices.
- `benchmarks/results/report.md` — judge-friendly Markdown report.

The memory guard measures process RSS and checks it against 2048 MB. This is a smoke check, not a guarantee for every deployment configuration. Before presenting fairness claims, use consented stratified validation data and report confidence intervals, missingness, false-positive/false-negative rates, and subgroup performance. The UI intentionally labels the synthetic report as such.

## Safety and limitations

Drishti Pulse estimates a pulse-like signal from facial color changes and should not be used for diagnosis, triage, or treatment. Lighting, motion, camera frame rate, skin tone, and compression affect quality. Khet Swarm is a compact acoustic anomaly detector; field noise and species variation require calibration. Sarkar OS is a safety aid, not an official eligibility decision. Always verify scheme details through official government channels, and never share OTPs, PINs, Aadhaar, or bank credentials based on an unsolicited message.

## License

This prototype is provided for hackathon and research demonstration use. Add the project’s chosen open-source license before production redistribution.
