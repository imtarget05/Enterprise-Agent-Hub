import json
import re
import hashlib
import os
from pathlib import Path
from typing import Dict, List, Set, Tuple
from collections import OrderedDict

RAW_DIRS = [
    "data/raw/provider",
    "data/raw/business",
]
OUTPUT_DIR = "data/processed"
OUTPUT_FILE = "cleaned_data.jsonl"
DEDUP_FILE = "dedup_removed.jsonl"
PII_PATTERNS = {
    "email": re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),
    "phone": re.compile(r"(\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
    "ip_address": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "api_key": re.compile(r"(?i)(api[_-]?key|secret|token)\s*[:=]\s*['\"]?\w+['\"]?"),
}

PII_PLACEHOLDERS = {
    "email": "[REDACTED_EMAIL]",
    "phone": "[REDACTED_PHONE]",
    "ssn": "[REDACTED_SSN]",
    "credit_card": "[REDACTED_CC]",
    "ip_address": "[REDACTED_IP]",
    "api_key": "[REDACTED_API_KEY]",
}

FUZZY_DUP_THRESHOLD = 0.92


def strip_pii(text: str) -> str:
    for key, pattern in PII_PATTERNS.items():
        text = pattern.sub(PII_PLACEHOLDERS[key], text)
    return text


def normalize_record(record: Dict) -> Dict:
    if all(k in record for k in ("instruction", "input", "output")):
        return record
    if "prompt" in record and "response" in record:
        return {
            "instruction": record.get("instruction", record["prompt"]),
            "input": record.get("input", ""),
            "output": record["response"],
        }
    if "question" in record and "answer" in record:
        return {
            "instruction": record["question"],
            "input": record.get("context", ""),
            "output": record["answer"],
        }
    if "text" in record:
        return {
            "instruction": record["text"],
            "input": "",
            "output": record.get("label", record.get("intent", "")),
        }
    keys = list(record.keys())
    if len(keys) >= 2:
        return {
            "instruction": str(record[keys[0]]),
            "input": str(record[keys[1]]) if len(keys) > 1 else "",
            "output": str(record[keys[-1]]),
        }
    return {
        "instruction": str(record.get("instruction", "")),
        "input": str(record.get("input", "")),
        "output": str(record.get("output", "")),
    }


def compute_hash(record: Dict) -> str:
    content = f"{record['instruction']}|{record['input']}|{record['output']}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def jaccard_similarity(a: str, b: str) -> float:
    set_a = set(a.lower().split())
    set_b = set(b.lower().split())
    if not set_a and not set_b:
        return 1.0
    return len(set_a & set_b) / len(set_a | set_b)


def dedup_exact(records: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
    seen: Set[str] = set()
    unique: List[Dict] = []
    removed: List[Dict] = []
    for r in records:
        h = compute_hash(r)
        if h in seen:
            removed.append(r)
        else:
            seen.add(h)
            unique.append(r)
    return unique, removed


def dedup_fuzzy(records: List[Dict], threshold: float = FUZZY_DUP_THRESHOLD) -> Tuple[List[Dict], List[Dict]]:
    unique: List[Dict] = []
    removed: List[Dict] = []
    for r in records:
        dup = False
        for u in unique:
            sim = jaccard_similarity(r["instruction"], u["instruction"])
            if sim >= threshold:
                dup = True
                break
        if dup:
            removed.append(r)
        else:
            unique.append(r)
    return unique, removed


def load_all_raw() -> List[Dict]:
    records: List[Dict] = []
    for raw_dir in RAW_DIRS:
        p = Path(raw_dir)
        if not p.exists():
            continue
        for fpath in sorted(p.glob("*.jsonl")):
            with open(fpath, "r") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        records.append(json.loads(line))
        for fpath in sorted(p.glob("*.json")):
            with open(fpath, "r") as f:
                data = json.load(f)
                if isinstance(data, list):
                    records.extend(data)
                else:
                    records.append(data)
    return records


def main():
    base = Path(__file__).resolve().parent.parent

    records = load_all_raw()
    print(f"Loaded {len(records)} raw records")

    normalized = [normalize_record(r) for r in records]
    normalized = [r for r in normalized if r["instruction"] and r["output"]]
    print(f"Normalized {len(normalized)} valid records")

    cleaned = []
    for r in normalized:
        cleaned.append({
            "instruction": strip_pii(r["instruction"]),
            "input": strip_pii(r["input"]),
            "output": strip_pii(r["output"]),
        })

    unique_exact, removed_exact = dedup_exact(cleaned)
    print(f"Exact dedup: {len(unique_exact)} kept, {len(removed_exact)} removed")

    unique, removed_fuzzy = dedup_fuzzy(unique_exact)
    print(f"Fuzzy dedup: {len(unique)} kept, {len(removed_fuzzy)} removed")

    os.makedirs(base / OUTPUT_DIR, exist_ok=True)
    output_path = base / OUTPUT_DIR / OUTPUT_FILE
    with open(output_path, "w") as f:
        for r in unique:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(unique)} records to {output_path}")

    dedup_path = base / OUTPUT_DIR / DEDUP_FILE
    all_removed = removed_exact + removed_fuzzy
    with open(dedup_path, "w") as f:
        for r in all_removed:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Logged {len(all_removed)} dedup records to {dedup_path}")


if __name__ == "__main__":
    main()
