# BHARAT-OS delivery TODO

- [x] **Healthcare sensing module:** Implement `/sensing/drishti_pulse.py` with real-time camera/video rPPG processing using OpenCV + NumPy/SciPy, forehead/cheek green-channel ROI extraction, a 0.7–4.0 Hz bandpass filter, FFT peak detection, heart-rate BPM estimation, HRV trends, facial micro-tremor/asymmetry stability scores, and a synthetic headless test-video generator with unit coverage.
- [x] **Agriculture sensing module:** Implement `/sensing/khet_swarm.py` with a lightweight audio spectrogram feature extractor using MFCC + spectral centroid through librosa/scipy, a compact classifier architecture for crop pest wingbeat/chewing anomalies, and an offline Hindi/English crop advisory lookup engine.
- [x] **Governance action module:** Implement `/action/sarkar_os.py` with local PII redaction that strips Aadhaar/phone/bank details before any external API call, a structured Uttar Pradesh + Central welfare-scheme eligibility matcher, and transcript scam/deepfake risk scoring.
- [x] **Unified dashboard:** Build a sleek mobile-responsive React/Tailwind dashboard under `/frontend` where users and judges can run all three modules with sample inputs plus opt-in live webcam/microphone modes, and can view benchmark/fairness results.
- [x] **Evaluation suite:** Implement `benchmarks/evaluate.py` to emit latency measurements, memory footprint with a `<2GB` check, and confusion matrices in JSON and Markdown.
- [x] **Documentation and delivery:** Add a comprehensive README with architecture diagrams, AIKosh dataset integration hooks, setup instructions, local/offline processing notes, and prepare clean commits to `main`. GitHub publication is pending the requested owner account authentication.

## Evidence notes
The checkboxes are updated after tests/build/HTTP verification and GitHub push evidence are available.
