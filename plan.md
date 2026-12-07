# BHARAT-OS implementation plan

## Product scope
BHARAT-OS is an edge-first, low-bandwidth dashboard for rural India that lets a user or hackathon judge exercise three local-first modules: Drishti Pulse (camera-based rPPG and kinematics), Khet Swarm (bio-acoustic crop pest detection), and Sarkar OS (PII redaction, scheme eligibility, and scam/deepfake transcript risk). The backend is a small FastAPI service with deterministic fallbacks so the prototype remains useful offline; the React/Tailwind interface is bundled into the same process for a single-command demo.

## Architecture
- `sensing/drishti_pulse.py`: OpenCV frame handling, forehead/cheek green-channel extraction, SciPy bandpass filtering, FFT peak detection, HRV trend and asymmetry/micro-tremor scores, plus synthetic video generation.
- `sensing/khet_swarm.py`: WAV decoding, MFCC/spectral-centroid feature extraction with librosa/scipy fallback, compact NumPy classifier, and Hindi/English advisory lookup.
- `action/sarkar_os.py`: local regex/entity PII masking, Uttar Pradesh + central scheme matcher, and transcript scam/deepfake risk scoring.
- `backend/main.py`: JSON API, sample-data routes, live webcam frame route, benchmark report route, and static frontend serving.
- `frontend/`: Vite React app styled with Tailwind; camera and microphone capabilities are progressive enhancements and never block sample-mode evaluation.
- `benchmarks/evaluate.py`: repeatable latency/memory benchmark with memory ceiling check and confusion matrices written to JSON and Markdown.

## Design
### Considered directions
- `0.06` — **Civic Signal Console**: dark graphite command center with high-visibility amber and teal signal accents.
- `0.04` — **Monsoon Field Notes**: paper-like cream canvas with earthy greens and hand-drawn annotations.
- `0.08` — **Solar Grid Utility**: bright white utility dashboard with red/blue government-service cues.

### Chosen: Civic Signal Console
- **Design movement:** contemporary mission-control UI fused with Indian public-service utility design.
- **Core principles:** signal over spectacle; readable at a glance; graceful offline fallbacks; trust through visible local processing.
- **Color philosophy:** graphite and ink create focus; electric teal marks healthy local signal; saffron is reserved for attention and confidence; mint and red communicate safe/risk states without relying on color alone.
- **Layout paradigm:** asymmetric split layout with a persistent left rail and stacked live signal cards; large typography anchors the current operating mode while compact metric chips compress evidence.
- **Signature elements:** a saffron vertical telemetry rail; pulse-dot status markers; thin signal-line motifs behind section headers.
- **Interaction philosophy:** every action reports what happened locally, what input was used, and what confidence means. Sample mode is one click; live mode is opt-in and permission-aware.
- **Animation:** subtle 2–6 second drift on background signal lines; 180ms panel transitions; pulse-dot breathing only for active sensors; no animation is required to understand a result.
- **Typography:** Inter for UI/body, Space Grotesk for display numerals and section headings; compact uppercase labels use letter spacing for scanability.
- **Brand essence:** “A local signal layer for Bharat’s everyday decisions.” Personality: grounded, vigilant, enabling.
- **Brand voice:** direct, calm, non-technical when possible. Example: “Your data stays on this device.” / “Run a sample first, then turn on live sensing.”
- **Wordmark & logo:** `BHARAT` set as a compact wordmark with a three-node signal mark replacing the hyphen; the UI uses a CSS-built node mark so no external asset is required.
- **Signature brand color:** `#f5a524` saffron signal amber.

## Delivery workflow
Use Python unit tests and the benchmark script as the source of truth for module behavior. Build the frontend into `frontend/dist`, run FastAPI on port 3000, exercise the JSON health/report endpoints, then commit the full source to `main` and create the requested public GitHub repository if the authenticated account has access.