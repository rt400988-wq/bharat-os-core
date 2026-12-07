# BHARAT-OS Benchmark & Fairness Report

Generated: `2026-12-07T18:02:32Z`
KCC source: **synthetic_fallback**; dataset `533a1a9c-0e1a-4242-b8ab-92fffb50ef13` under **Open Government License, India**.

## Runtime budget

- Resident RSS: **259.37 MB**
- Memory ceiling: **2048 MB**
- Under 2 GB: **PASS**

## Latency

| Module | Mean (ms) | P95 (ms) | Min (ms) |
| --- | ---: | ---: | ---: |
| drishti_rppg | 13.223 | 13.639 | 12.86 |
| khet_bioacoustic | 352.093 | 926.263 | 14.262 |
| sarkar_risk | 0.051 | 0.125 | 0.007 |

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

## KCC grounding and scheme evaluation

The slice contains **5** sanitized records across **3** districts and **4** crops; Uttar Pradesh priority hits: **5**.

Khet advisory source hits: **5 / 5**.

| Topic | Queries | Answer signal | Coverage |
| --- | ---: | ---: | ---: |
| pm-kisan | 1 | 1 | 1.0 |
| crop-insurance | 1 | 1 | 1.0 |
| state-subsidy | 1 | 1 | 1.0 |

## Fairness and data limitations

KCC query-answer coverage is not a clinical or population-level fairness claim. Add stratified, consented labels by crop, language, skin tone, lighting, device, and region before making population-level claims.
