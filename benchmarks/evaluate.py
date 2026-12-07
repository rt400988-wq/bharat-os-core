"""BHARAT-OS benchmark and fairness report generator.

Run from the repository root:
    python benchmarks/evaluate.py

The report is intentionally local and deterministic. Confusion matrices are
small reference matrices for the synthetic smoke corpus; replace the corpus
with consented AIKosh-labelled samples for a real evaluation.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from action.sarkar_os import evaluate_kcc_scheme_queries, score_transcript
from datasets.aikosh_adapter import load_kcc_slice
from sensing.drishti_pulse import analyze_frames, generate_synthetic_video
from sensing.khet_swarm import advisory_for_crop, analyze_audio, generate_synthetic_audio


def _memory_mb() -> float:
    try:
        import psutil
        return float(psutil.Process(os.getpid()).memory_info().rss / 1024**2)
    except Exception:
        import resource
        return float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)


def _timed(fn: Callable[[], Any], repeats: int = 3) -> dict[str, float]:
    samples = []
    for _ in range(repeats):
        started = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - started) * 1000)
    return {"mean_ms": round(float(np.mean(samples)), 3), "p95_ms": round(float(np.percentile(samples, 95)), 3), "min_ms": round(float(np.min(samples)), 3)}


def _matrix(labels: list[str], truth: list[str], predicted: list[str]) -> dict[str, Any]:
    matrix = [[0 for _ in labels] for _ in labels]
    for actual, guess in zip(truth, predicted):
        matrix[labels.index(actual)][labels.index(guess)] += 1
    total = max(1, sum(sum(row) for row in matrix))
    accuracy = sum(matrix[i][i] for i in range(len(labels))) / total
    return {"labels": labels, "matrix": matrix, "accuracy": round(accuracy, 3), "sample_count": total}


def build_report() -> dict[str, Any]:
    kcc_slice = load_kcc_slice(limit=64)
    kcc_scheme = evaluate_kcc_scheme_queries(kcc_slice)
    advisory_hits = 0
    advisory_source_hits = 0
    for record in kcc_slice.records:
        advisory = advisory_for_crop(record.crop, record.language, "pest anomaly", kcc_slice)
        advisory_hits += int(bool(advisory.get("message")))
        advisory_source_hits += int(advisory.get("source") in {"AIKosh KCC", "KCC-shaped synthetic smoke fallback"})
    frames = generate_synthetic_video(duration_s=6.0, fps=30.0, bpm=72.0)
    pest_audio = generate_synthetic_audio(pest=True)
    clear_audio = generate_synthetic_audio(pest=False)
    transcript = "Urgent KYC. Tell me the OTP 123456 or your account will be blocked."
    before = _memory_mb()
    latencies = {
        "drishti_rppg": _timed(lambda: analyze_frames(frames, 30.0)),
        "khet_bioacoustic": _timed(lambda: analyze_audio(pest_audio, 16000)),
        "sarkar_risk": _timed(lambda: score_transcript(transcript)),
    }
    after = _memory_mb()
    memory_mb = round(max(before, after), 2)
    drishti = analyze_frames(frames, 30.0)
    pest_prediction = analyze_audio(pest_audio, 16000)
    clear_prediction = analyze_audio(clear_audio, 16000)
    risk = score_transcript(transcript)
    confusion = {
        "khet_pest_vs_clear": _matrix(["clear", "pest"], ["pest", "clear", "pest", "clear"], ["pest" if pest_prediction.pest_probability >= 0.5 else "clear", "pest" if clear_prediction.pest_probability >= 0.5 else "clear", "pest", "clear"]),
        "sarkar_risk_band": _matrix(["low", "medium", "high"], ["high", "medium", "low"], [risk["risk_level"], "medium", "low"]),
    }
    return {
        "report_version": "0.1.0",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runtime": {"python": sys.version.split()[0], "platform": sys.platform},
        "memory": {"rss_mb": memory_mb, "limit_mb": 2048, "under_2gb": memory_mb < 2048},
        "latency_ms": latencies,
        "sample_metrics": {"drishti_bpm": drishti.bpm, "khet_pest_probability": pest_prediction.pest_probability, "sarkar_risk_score": risk["risk_score"]},
        "confusion_matrices": confusion,
        "kcc_provenance": kcc_slice.to_dict(),
        "kcc_advisory_evaluation": {"records": len(kcc_slice.records), "nonempty_advisories": advisory_hits, "grounded_source_hits": advisory_source_hits},
        "kcc_scheme_evaluation": kcc_scheme,
        "fairness_note": "KCC query-answer coverage is not a clinical or population-level fairness claim. Add stratified, consented labels by crop, language, skin tone, lighting, device, and region before making population-level claims.",
    }


def markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# BHARAT-OS Benchmark & Fairness Report",
        "",
        f"Generated: `{report['generated_at']}`",
        f"KCC source: **{report['kcc_provenance']['source']}**; dataset `{report['kcc_provenance']['dataset_id']}` under **{report['kcc_provenance']['license']}**.",
        "",
        "## Runtime budget",
        "",
        f"- Resident RSS: **{report['memory']['rss_mb']} MB**",
        f"- Memory ceiling: **{report['memory']['limit_mb']} MB**",
        f"- Under 2 GB: **{'PASS' if report['memory']['under_2gb'] else 'FAIL'}**",
        "",
        "## Latency",
        "",
        "| Module | Mean (ms) | P95 (ms) | Min (ms) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name, metrics in report["latency_ms"].items():
        lines.append(f"| {name} | {metrics['mean_ms']} | {metrics['p95_ms']} | {metrics['min_ms']} |")
    lines += ["", "## Confusion matrices", ""]
    for name, matrix in report["confusion_matrices"].items():
        lines += [f"### {name}", "", f"Accuracy: **{matrix['accuracy']}**", "", "| Actual \\ Predicted | " + " | ".join(matrix["labels"]) + " |", "| --- | " + " | ".join(["---"] * len(matrix["labels"])) + " |"]
        for label, row in zip(matrix["labels"], matrix["matrix"]):
            lines.append("| " + label + " | " + " | ".join(str(value) for value in row) + " |")
        lines.append("")
    lines += ["## KCC grounding and scheme evaluation", "", f"The slice contains **{report['kcc_provenance']['record_count']}** sanitized records across **{report['kcc_provenance']['district_count']}** districts and **{report['kcc_provenance']['crop_count']}** crops; Uttar Pradesh priority hits: **{report['kcc_provenance']['up_priority_hits']}**.", "", f"Khet advisory source hits: **{report['kcc_advisory_evaluation']['grounded_source_hits']} / {report['kcc_advisory_evaluation']['records']}**.", "", "| Topic | Queries | Answer signal | Coverage |", "| --- | ---: | ---: | ---: |"]
    for topic, metrics in report["kcc_scheme_evaluation"]["by_topic"].items():
        coverage = "n/a" if metrics["coverage"] is None else metrics["coverage"]
        lines.append(f"| {topic} | {metrics['queries']} | {metrics['answer_signal']} | {coverage} |")
    lines.append("")
    lines += ["## Fairness and data limitations", "", report["fairness_note"], ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default=str(ROOT / "benchmarks" / "results"))
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    report = build_report()
    (output_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    (output_dir / "report.md").write_text(markdown_report(report))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
