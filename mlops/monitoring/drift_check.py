import json
import os
import sys
import time
import hashlib
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
from datetime import datetime, timedelta

import numpy as np
from scipy.stats import ks_2samp, wasserstein_distance
from scipy.spatial.distance import jensen_shannon

try:
    import mlflow
    from mlflow.tracking import MlflowClient
    HAS_MLFLOW = True
except ImportError:
    HAS_MLFLOW = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("drift_check")

DRIFT_THRESHOLD_KS = 0.05
DRIFT_THRESHOLD_JS = 0.1
LATENCY_P95_THRESHOLD_MS = 5000
TOKEN_COST_THRESHOLD_PER_REQ = 0.05
ALERT_LOOKBACK_WINDOW = 100

REFERENCE_DATA_PATH = "data/processed/ner_data.jsonl"
RECENT_LOGS_PATH = "logs/recent_queries.jsonl"
ALERT_LOG_PATH = "monitoring/alerts.jsonl"


def load_jsonl(path: str) -> List[Dict]:
    records = []
    p = Path(path)
    if not p.exists():
        return records
    with open(p, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return records


def get_text_lengths(records: List[Dict]) -> np.ndarray:
    lengths = []
    for r in records:
        text = " ".join(str(r.get(k, "")) for k in ("instruction", "input", "output"))
        lengths.append(len(text.split()))
    return np.array(lengths)


def get_intent_distribution(records: List[Dict]) -> Dict[str, float]:
    counts = defaultdict(int)
    for r in records:
        intent = r.get("intent", "unknown")
        counts[intent] += 1
    total = sum(counts.values()) or 1
    return {k: v / total for k, v in counts.items()}


def get_token_estimate(text: str) -> int:
    return len(text) // 4


def compute_ks_drift(reference: np.ndarray, recent: np.ndarray) -> float:
    if len(reference) == 0 or len(recent) == 0:
        return 0.0
    stat, pvalue = ks_2samp(reference, recent)
    return pvalue


def compute_js_divergence(ref_dist: Dict[str, float], recent_dist: Dict[str, float]) -> float:
    all_keys = set(ref_dist.keys()) | set(recent_dist.keys())
    p = np.array([ref_dist.get(k, 1e-10) for k in all_keys])
    q = np.array([recent_dist.get(k, 1e-10) for k in all_keys])
    p = p / p.sum()
    q = q / q.sum()
    m = 0.5 * (p + q)
    js = 0.5 * (np.sum(p * np.log(p / m)) + np.sum(q * np.log(q / m)))
    return float(js)


def check_text_length_drift(ref_records: List[Dict], recent_records: List[Dict]) -> Optional[Dict]:
    ref_lengths = get_text_lengths(ref_records)
    recent_lengths = get_text_lengths(recent_records)

    if len(ref_lengths) < 10 or len(recent_lengths) < 10:
        return None

    ks_p = compute_ks_drift(ref_lengths, recent_lengths)
    wass_dist = float(wasserstein_distance(ref_lengths, recent_lengths))

    drift_detected = ks_p < DRIFT_THRESHOLD_KS

    return {
        "metric": "text_length_distribution",
        "ks_pvalue": round(ks_p, 6),
        "wasserstein_distance": round(wass_dist, 4),
        "ref_mean": float(np.mean(ref_lengths)),
        "recent_mean": float(np.mean(recent_lengths)),
        "ref_std": float(np.std(ref_lengths)),
        "recent_std": float(np.std(recent_lengths)),
        "drift_detected": drift_detected,
        "threshold": DRIFT_THRESHOLD_KS,
    }


def check_intent_drift(ref_records: List[Dict], recent_records: List[Dict]) -> Optional[Dict]:
    ref_dist = get_intent_distribution(ref_records)
    recent_dist = get_intent_distribution(recent_records)

    if not ref_dist or not recent_dist:
        return None

    js_div = compute_js_divergence(ref_dist, recent_dist)
    drift_detected = js_div > DRIFT_THRESHOLD_JS

    return {
        "metric": "intent_distribution",
        "js_divergence": round(js_div, 6),
        "ref_distribution": ref_dist,
        "recent_distribution": recent_dist,
        "drift_detected": drift_detected,
        "threshold": DRIFT_THRESHOLD_JS,
    }


def check_latency_and_cost(recent_records: List[Dict]) -> Dict:
    latencies = []
    token_counts = []
    for r in recent_records:
        if "latency_ms" in r:
            latencies.append(r["latency_ms"])
        if "total_tokens" in r:
            token_counts.append(r["total_tokens"])

    result = {
        "metric": "latency_and_cost",
        "latency_p50_ms": 0,
        "latency_p95_ms": 0,
        "latency_p99_ms": 0,
        "avg_tokens_per_request": 0,
        "estimated_cost_per_request": 0,
        "latency_alert": False,
        "cost_alert": False,
    }

    if latencies:
        arr = np.array(latencies)
        result["latency_p50_ms"] = float(np.percentile(arr, 50))
        result["latency_p95_ms"] = float(np.percentile(arr, 95))
        result["latency_p99_ms"] = float(np.percentile(arr, 99))
        result["latency_alert"] = result["latency_p95_ms"] > LATENCY_P95_THRESHOLD_MS

    avg_tokens = float(np.mean(token_counts)) if token_counts else 512
    result["avg_tokens_per_request"] = round(avg_tokens, 1)
    result["estimated_cost_per_request"] = round(avg_tokens * 0.000015, 6)
    result["cost_alert"] = result["estimated_cost_per_request"] > TOKEN_COST_THRESHOLD_PER_REQ

    return result


def log_alert(alert: Dict):
    alert_path = Path(ALERT_LOG_PATH)
    alert_path.parent.mkdir(parents=True, exist_ok=True)

    alert["timestamp"] = datetime.utcnow().isoformat()
    alert["alert_id"] = hashlib.md5(
        json.dumps(alert, sort_keys=True).encode()
    ).hexdigest()[:12]

    with open(alert_path, "a") as f:
        f.write(json.dumps(alert, ensure_ascii=False) + "\n")

    if HAS_MLFLOW:
        try:
            with mlflow.start_run(run_name="drift_check", nested=True):
                mlflow.log_metrics({
                    f"drift/{alert.get('metric', 'unknown')}/drift_detected": 1.0 if alert.get("drift_detected") else 0.0,
                })
                mlflow.log_param(f"drift/{alert['alert_id']}", json.dumps(alert))
        except Exception:
            pass

    level = "WARNING" if alert.get("drift_detected") or alert.get("latency_alert") or alert.get("cost_alert") else "INFO"
    logger.log(getattr(logging, level), f"Alert: {json.dumps(alert, indent=2)}")


def run_full_check():
    base = Path(__file__).resolve().parent.parent
    ref_path = base / REFERENCE_DATA_PATH
    recent_path = base / RECENT_LOGS_PATH
    alert_path_obj = base / ALERT_LOG_PATH

    ref_records = load_jsonl(str(ref_path))
    recent_records = load_jsonl(str(recent_path))

    if not ref_records:
        logger.warning(f"No reference data found at {ref_path}")
        return

    if not recent_records:
        logger.info("No recent query logs found; skipping drift check")
        return

    recent_records = recent_records[-ALERT_LOOKBACK_WINDOW:]

    logger.info(f"Reference: {len(ref_records)} records, Recent: {len(recent_records)} records")

    drift_result = check_text_length_drift(ref_records, recent_records)
    if drift_result:
        log_alert(drift_result)

    intent_result = check_intent_drift(ref_records, recent_records)
    if intent_result:
        log_alert(intent_result)

    perf_result = check_latency_and_cost(recent_records)
    log_alert(perf_result)

    drift_count = sum([
        1 if drift_result and drift_result.get("drift_detected") else 0,
        1 if intent_result and intent_result.get("drift_detected") else 0,
        1 if perf_result.get("latency_alert") else 0,
        1 if perf_result.get("cost_alert") else 0,
    ])

    summary = {
        "metric": "summary",
        "timestamp": datetime.utcnow().isoformat(),
        "total_checks": 3,
        "alerts_triggered": drift_count,
        "reference_records": len(ref_records),
        "recent_records": len(recent_records),
        "status": "ALERT" if drift_count > 0 else "OK",
    }
    logger.info(f"Drift check summary: {json.dumps(summary, indent=2)}")

    if HAS_MLFLOW:
        try:
            client = setup_mlflow(experiment_name="drift-monitoring", set_experiment=True)
            with mlflow.start_run(run_name=f"drift_check_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"):
                mlflow.log_metrics({
                    "drift/alert_count": drift_count,
                    "drift/reference_size": len(ref_records),
                    "drift/recent_size": len(recent_records),
                })
        except Exception as e:
            logger.debug(f"MLflow logging skipped: {e}")

    return summary


def simulate_recent_logs(num_records: int = 50):
    base = Path(__file__).resolve().parent.parent
    ref_path = base / REFERENCE_DATA_PATH
    recent_path = base / RECENT_LOGS_PATH
    recent_path.parent.mkdir(parents=True, exist_ok=True)

    ref_records = load_jsonl(str(ref_path))
    if not ref_records:
        logger.warning("No reference data to simulate from")
        return

    import random
    sample = random.choices(ref_records, k=min(num_records, len(ref_records)))
    for r in sample:
        r["latency_ms"] = random.uniform(100, 8000)
        r["total_tokens"] = random.randint(50, 2000)
        r["query_timestamp"] = datetime.utcnow().isoformat()

    with open(recent_path, "w") as f:
        for r in sample:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    logger.info(f"Simulated {len(sample)} recent query logs at {recent_path}")


def setup_mlflow(experiment_name: str = "drift-monitoring", set_experiment: bool = True):
    if not HAS_MLFLOW:
        return None
    import mlflow
    mlflow_dir = os.path.abspath("mlruns")
    os.makedirs(mlflow_dir, exist_ok=True)
    mlflow.set_tracking_uri(f"file:{mlflow_dir}")
    if set_experiment:
        experiment = mlflow.get_experiment_by_name(experiment_name)
        if experiment is None:
            mlflow.create_experiment(experiment_name)
        mlflow.set_experiment(experiment_name)
    return MlflowClient()


def main():
    import argparse
    parser = argparse.ArgumentParser(description="MLOps Drift Check for Enterprise Agent Hub")
    parser.add_argument("--simulate", action="store_true", help="Generate simulated recent query logs")
    parser.add_argument("--records", type=int, default=50, help="Number of simulated records")
    parser.add_argument("--run", action="store_true", default=True, help="Run full drift check")
    parser.add_argument("--schedule", type=int, default=0, help="Run periodically every N seconds")

    args = parser.parse_args()

    if args.simulate:
        simulate_recent_logs(args.records)

    if args.schedule > 0:
        logger.info(f"Scheduled drift check every {args.schedule}s")
        while True:
            run_full_check()
            time.sleep(args.schedule)
    else:
        run_full_check()


if __name__ == "__main__":
    main()
