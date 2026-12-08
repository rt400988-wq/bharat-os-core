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
├── datasets/aikosh_adapter.py   # AIKosh SDK download, sanitization, stratified KCC slice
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

### 4-CPU, 8 GB RAM, 20 GB VM

Copy `.env.example` to `.env` and replace the sample address with the VM public IP in sslip.io form:

```bash
cp .env.example .env
# Edit DOMAIN=VM_PUBLIC_IP.sslip.io and optionally set AIKOSH_API_KEY
./scripts/deploy_vm.sh
```

`docker-compose.vm.yml` runs the app with `caddy:alpine`. Caddy listens on ports 80 and 443 and obtains Automatic HTTPS for `DOMAIN`, so browser webcam and microphone permissions work on the Drishti Pulse and Khet Swarm pages. The script checks free disk space, fast-forwards `main`, rebuilds the app, runs `python benchmarks/evaluate.py` inside the app container, and prunes dangling Docker images.

The AIKosh adapter requires at least 500 MB of free space before a download. After selecting the stratified sanitized slice, it deletes the archive and extracted raw files and keeps only a compact JSONL slice in `data/kcc/`. The directory is mounted into the app container and remains outside Git.

### Render

`render.yaml` defines a Docker web service using the existing `Dockerfile`, binds the platform-provided `PORT` (defaulting to `3000`), and configures `/api/health` as the health check. Set the optional `AIKOSH_API_KEY` environment variable in Render to download and evaluate the official KCC dataset at runtime; keep raw downloads outside Git.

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

## AIKosh KCC dataset integration

The Khet and Sarkar paths are grounded in the official IndiaAI AIKosh **Kisan Call Centre (KCC) - Transcripts of farmers queries and answers** dataset, identifier `533a1a9c-0e1a-4242-b8ab-92fffb50ef13`, licensed under the **Open Government License, India**. `datasets/aikosh_adapter.py` calls `aikosh.set_access_key(os.environ["AIKOSH_API_KEY"])`, fetches `aikosh.get_metadata("dataset", DATASET_ID)`, downloads to `./data/kcc/`, strips Aadhaar and phone patterns, and selects a deterministic district/crop-stratified slice with Uttar Pradesh districts prioritized when present. `data/kcc/*` is gitignored; only `.gitkeep` is tracked.

When `AIKOSH_API_KEY` is unset, unavailable, or the SDK cannot retrieve usable tabular files, the loader returns a deterministic five-record synthetic KCC-shaped smoke slice. Reports always label `source` as `aikosh` or `synthetic_fallback`, so CI results must not be presented as a real-data evaluation when the fallback is used.

1. **Drishti:** convert consented AIKosh video samples into OpenCV BGR frames and call `analyze_frames(frames, fps)`. Keep lighting, camera type, skin-tone strata, and motion metadata in the evaluation manifest.
2. **Khet:** convert labelled WAV/FLAC recordings into `(samples, sample_rate)` and call `extract_features(samples, sr)` or `analyze_audio(samples, sr, crop)`. Keep crop, pest class, microphone/device, wind, and machinery metadata.
3. **Sarkar:** map consented Hindi/English transcript rows into `score_transcript(text)` and keep the intended label taxonomy separate from the rule engine.
4. **Benchmarks:** `build_report()` records dataset provenance, district/crop counts, UP priority hits, KCC advisory grounding, and coverage of PM-KISAN, crop-insurance, and state-subsidy query topics. Do not aggregate away small or under-represented groups in a production evaluation.

The adapter never commits raw PII or transcript files. Source notes and SDK references are kept in `docs/aikosh_sources.md`; the raw download directory remains local and ignored.

## Evaluation and fairness

Run:

```bash
python benchmarks/evaluate.py
```

The command writes:

- `benchmarks/results/report.json` — machine-readable latency, memory, sample metrics, and confusion matrices.
- `benchmarks/results/report.md` — judge-friendly Markdown report.

The memory guard measures process RSS and checks it against 2048 MB. This is a smoke check, not a guarantee for every deployment configuration. Before presenting fairness claims, use consented stratified validation data and report confidence intervals, missingness, false-positive/false-negative rates, and subgroup performance. The report explicitly identifies the KCC dataset ID, license, and whether real AIKosh data or the synthetic fallback was used.

## Safety and limitations

Drishti Pulse estimates a pulse-like signal from facial color changes and should not be used for diagnosis, triage, or treatment. Lighting, motion, camera frame rate, skin tone, and compression affect quality. Khet Swarm is a compact acoustic anomaly detector; field noise and species variation require calibration. Sarkar OS is a safety aid, not an official eligibility decision. Always verify scheme details through official government channels, and never share OTPs, PINs, Aadhaar, or bank credentials based on an unsolicited message.

## License

This prototype is provided for hackathon and research demonstration use. Add the project’s chosen open-source license before production redistribution.
