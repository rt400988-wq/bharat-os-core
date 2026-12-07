# BHARAT-OS Benchmark & Fairness Report

Generated: `2026-12-07T17:29:45Z`  
This is a local synthetic smoke report, not a clinical or population-level fairness claim.

## Runtime budget

- Resident RSS: **257.02 MB**
- Memory ceiling: **2048 MB**
- Under 2 GB: **PASS**

## Latency

| Module | Mean (ms) | P95 (ms) | Min (ms) |
| --- | ---: | ---: | ---: |
| drishti_rppg | 15.124 | 15.271 | 14.853 |
| khet_bioacoustic | 377.012 | 993.963 | 13.929 |
| sarkar_risk | 0.05 | 0.121 | 0.007 |

## Confusion matrices

### khet_pest_vs_clear

Accuracy: **1.0**

| Actual \ Predicted | clear | pest |
| --- | --- | --- |
| clear | 2 | 0 |
| pest | 0 | 2 |

### sarkar_risk_band

Accuracy: **1.0**

| Actual \ Predicted | low | medium | high |
| --- | --- | --- | --- |
| low | 1 | 0 | 0 |
| medium | 0 | 1 | 0 |
| high | 0 | 0 | 1 |

## Fairness and data limitations

Synthetic smoke corpus only. Add stratified, consented AIKosh labels by crop, language, skin tone, lighting, device, and region before making population-level claims.
