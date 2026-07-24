import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import spacy
    HAS_SPACY = True
except ImportError:
    HAS_SPACY = False

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_REGEX = re.compile(r"(\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}")
DATE_REGEX = re.compile(
    r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2}|"
    r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    r"\s+\d{1,2},?\s+\d{4}|"
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
    r"|(?:mon|tue|wed|thu|fri|sat|sun))",
    re.IGNORECASE,
)

PRODUCT_KEYWORDS = [
    "qwen", "gpt", "llama", "bert", "enterprise agent", "hub", "copilot",
    "assistant", "chatbot", "api", "sdk", "platform", "dashboard",
    "analytics", "integration", "pipeline", "workflow", "bot",
]

CUSTOMER_NAME_PREFIXES = ["mr", "mrs", "ms", "dr", "prof", "ceo", "cfo", "cto"]


def extract_regex_entities(text: str) -> Dict[str, List[str]]:
    entities: Dict[str, List[str]] = {
        "emails": list(set(EMAIL_REGEX.findall(text))),
        "phones": list(set(PHONE_REGEX.findall(text))),
        "dates": list(set(DATE_REGEX.findall(text))),
    }
    entities["emails"] = [e for e in entities["emails"] if len(e) > 5]
    entities["phones"] = [p for p in entities["phones"] if len(p.strip()) >= 7]
    entities["dates"] = [d for d in entities["dates"] if len(d.strip()) >= 3]
    return entities


def extract_product_names(text: str) -> List[str]:
    found: List[str] = []
    text_lower = text.lower()
    for kw in PRODUCT_KEYWORDS:
        if kw in text_lower:
            matches = re.finditer(re.escape(kw), text_lower, re.IGNORECASE)
            for m in matches:
                found.append(text[m.start():m.end()])
    return list(set(found))


def extract_customer_names_spacy(doc) -> List[str]:
    names: List[str] = []
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            names.append(ent.text)
    return names


def extract_customer_names_regex(tokens: List[str]) -> List[str]:
    names: List[str] = []
    for i, token in enumerate(tokens):
        if token.lower().rstrip(".") in CUSTOMER_NAME_PREFIXES and i + 1 < len(tokens):
            candidate = f"{token} {tokens[i + 1]}"
            if tokens[i + 1][0].isupper():
                names.append(candidate)
    for i, token in enumerate(tokens):
        if token[0].isupper() and i + 1 < len(tokens) and tokens[i + 1][0].isupper():
            if len(token) > 1 and len(tokens[i + 1]) > 1:
                names.append(f"{token} {tokens[i + 1]}")
    seen: List[str] = []
    for name in names:
        clean = name.strip().strip(".,!?")
        if clean and clean not in seen:
            seen.append(clean)
    return seen


def extract_all_entities(text: str) -> Dict[str, List[str]]:
    entities: Dict[str, List[str]] = {}
    regex_ents = extract_regex_entities(text)
    entities.update(regex_ents)

    products = extract_product_names(text)
    if products:
        entities["products"] = products

    names: List[str] = []
    if HAS_SPACY:
        try:
            nlp = spacy.load("en_core_web_sm")
            doc = nlp(text)
            names = extract_customer_names_spacy(doc)
        except OSError:
            tokens = re.findall(r"\b\w+\b", text)
            names = extract_customer_names_regex(tokens)
    else:
        tokens = re.findall(r"\b\w+\b", text)
        names = extract_customer_names_regex(tokens)

    if names:
        entities["customer_names"] = names

    return entities


def process_file(input_path: Path, output_path: Path):
    records: List[Dict] = []
    with open(input_path, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))

    total_entities = 0
    for r in records:
        text = f"{r.get('instruction', '')} {r.get('input', '')} {r.get('output', '')}"
        entities = extract_all_entities(text)
        r["entities"] = entities
        total_entities += sum(len(v) for v in entities.values())

    with open(output_path, "w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"  Extracted {total_entities} entities from {len(records)} records")
    print(f"  Wrote to {output_path}")


def main():
    base = Path(__file__).resolve().parent.parent
    data_dir = base / "data" / "processed"
    output_dir = base / "data" / "processed"
    os.makedirs(output_dir, exist_ok=True)

    if HAS_SPACY:
        try:
            spacy.load("en_core_web_sm")
        except OSError:
            print("spaCy model not found; run: python -m spacy download en_core_web_sm")
            print("Falling back to regex-based NER")

    input_file = data_dir / "labeled_data.jsonl"
    fallback_files = [
        data_dir / "cleaned_data.jsonl",
    ]

    if not input_file.exists():
        for fb in fallback_files:
            if fb.exists():
                input_file = fb
                break

    if input_file.exists():
        output_file = output_dir / "ner_data.jsonl"
        print(f"Processing {input_file}...")
        process_file(input_file, output_file)
    else:
        print("No input data found. Run clean.py and intent_labels.py first.")
        sample_text = (
            "Send an email to Mr. John Smith at john.smith@acme.com about the "
            "Qwen Enterprise Agent Hub deployment scheduled for next Monday. "
            "Call +1-555-123-4567 for details."
        )
        print(f"Running sample extraction on: '{sample_text}'")
        entities = extract_all_entities(sample_text)
        print(f"Extracted entities: {json.dumps(entities, indent=2)}")

    print("NER extraction complete")
    import os


if __name__ == "__main__":
    main()
