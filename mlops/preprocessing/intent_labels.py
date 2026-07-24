import json
import re
import os
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

INTENT_KEYWORDS: Dict[str, List[str]] = {
    "email": [
        "email", "mail", "inbox", "send email", "compose", "outlook", "gmail",
        "draft", "forward", "reply", "attachment", "cc", "bcc", "subject line",
        "spam", "folder",
    ],
    "calendar": [
        "calendar", "schedule", "meeting", "appointment", "book", "reserve",
        "event", "reminder", "invite", "timeslot", "availability", "busy",
        "free slot", "recurring", "google calendar", "outlook calendar",
    ],
    "contact": [
        "contact", "address book", "phonebook", "directory", "add contact",
        "update contact", "delete contact", "search contact", "crm",
        "lead", "prospect", "customer", "supplier",
    ],
    "content": [
        "document", "file", "upload", "download", "share", "folder",
        "create doc", "edit", "template", "pdf", "word", "excel",
        "powerpoint", "slide", "spreadsheet", "note", "content",
        "wiki", "knowledge base", "article", "blog",
    ],
    "research": [
        "search", "research", "find", "look up", "investigate", "analyze",
        "report", "summary", "insight", "trend", "market", "competitor",
        "news", "article", "web", "browse", "explore", "discover",
    ],
    "data": [
        "data", "database", "query", "sql", "dashboard", "analytics",
        "reporting", "metrics", "kpi", "statistics", "chart", "graph",
        "pipeline", "etl", "export", "import", "csv", "json", "api",
        "integration", "sync", "backup",
    ],
}

FALLBACK_INTENT = "general"


def keyword_label(text: str) -> Tuple[str, float]:
    text_lower = text.lower()
    scores: Dict[str, int] = {}
    for intent, keywords in INTENT_KEYWORDS.items():
        score = 0
        for kw in keywords:
            count = len(re.findall(re.escape(kw), text_lower))
            score += count
        if score > 0:
            scores[intent] = score
    if not scores:
        return FALLBACK_INTENT, 0.0
    best = max(scores, key=scores.get)
    confidence = min(scores[best] / 5.0, 1.0)
    return best, confidence


SYNTHETIC_TRAINING_DATA: List[Tuple[str, str]] = [
    ("send an email to john about the project update", "email"),
    ("check my inbox for new messages", "email"),
    ("forward this attachment to the team", "email"),
    ("schedule a meeting for next monday", "calendar"),
    ("check my calendar for available slots", "calendar"),
    ("book a conference room for 3pm", "calendar"),
    ("find john's phone number in contacts", "contact"),
    ("add a new contact for acme corp", "contact"),
    ("update the address for this customer", "contact"),
    ("create a new document for the proposal", "content"),
    ("upload the quarterly report to the shared folder", "content"),
    ("edit the spreadsheet with the latest numbers", "content"),
    ("research the latest trends in ai", "research"),
    ("search for competitors in the market", "research"),
    ("find news about the company", "research"),
    ("run a query on the sales database", "data"),
    ("show me the dashboard for this quarter", "data"),
    ("export the data to csv", "data"),
    ("what's the weather like today", "general"),
    ("tell me a joke", "general"),
    ("how does this work", "general"),
    ("set up a recurring meeting every week", "calendar"),
    ("create a distribution list for the team", "contact"),
    ("delete old files from the archive", "content"),
    ("analyze the customer churn rate", "data"),
    ("summarize the latest industry report", "research"),
    ("schedule an email campaign", "email"),
    ("merge these contacts into one record", "contact"),
    ("build a new analytics pipeline", "data"),
]


class IntentClassifier:
    def __init__(self):
        self.pipeline: Optional[Pipeline] = None
        self.vectorizer: Optional[TfidfVectorizer] = None
        self._trained = False

    def train(self, data: Optional[List[Tuple[str, str]]] = None):
        if data is None:
            data = SYNTHETIC_TRAINING_DATA
        texts, labels = zip(*data)
        self.pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 3), max_features=5000)),
            ("clf", LogisticRegression(max_iter=1000, multi_class="multinomial")),
        ])
        self.pipeline.fit(texts, labels)
        self.vectorizer = self.pipeline.named_steps["tfidf"]
        self._trained = True

    def predict(self, text: str) -> Tuple[str, float]:
        if not self._trained:
            self.train()
        probs = self.pipeline.predict_proba([text])[0]
        pred = self.pipeline.predict([text])[0]
        confidence = float(np.max(probs))
        return pred, confidence

    def predict_with_keyword_fallback(self, text: str, threshold: float = 0.6) -> Tuple[str, float]:
        kw_intent, kw_conf = keyword_label(text)
        if kw_conf >= 0.8:
            return kw_intent, kw_conf
        if not self._trained:
            self.train()
        ml_intent, ml_conf = self.predict(text)
        if ml_conf >= threshold:
            return ml_intent, ml_conf
        return kw_intent if kw_conf > ml_conf else ml_intent, max(kw_conf, ml_conf)

    def save(self, path: str):
        with open(path, "wb") as f:
            pickle.dump({"pipeline": self.pipeline, "trained": self._trained}, f)

    def load(self, path: str):
        with open(path, "rb") as f:
            data = pickle.load(f)
        self.pipeline = data["pipeline"]
        self._trained = data["trained"]
        if self.pipeline:
            self.vectorizer = self.pipeline.named_steps["tfidf"]


def process_file(input_path: Path, output_path: Path, classifier: IntentClassifier):
    records: List[Dict] = []
    with open(input_path, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))

    labeled = []
    for r in records:
        text = f"{r.get('instruction', '')} {r.get('input', '')} {r.get('output', '')}"
        intent, confidence = classifier.predict_with_keyword_fallback(text)
        labeled.append({**r, "intent": intent, "intent_confidence": round(confidence, 4)})

    intent_counts = {}
    for r in labeled:
        intent_counts[r["intent"]] = intent_counts.get(r["intent"], 0) + 1
    print(f"  Intent distribution: {intent_counts}")

    with open(output_path, "w") as f:
        for r in labeled:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"  Wrote {len(labeled)} records to {output_path}")


def main():
    base = Path(__file__).resolve().parent.parent
    data_dir = base / "data" / "processed"
    output_dir = base / "data" / "processed"
    os.makedirs(output_dir, exist_ok=True)

    classifier = IntentClassifier()
    classifier.train()
    print("Intent classifier trained on synthetic dataset")

    model_dir = base / "models"
    os.makedirs(model_dir, exist_ok=True)
    classifier.save(str(model_dir / "intent_classifier.pkl"))
    print(f"Model saved to {model_dir / 'intent_classifier.pkl'}")

    input_file = data_dir / "cleaned_data.jsonl"
    if input_file.exists():
        output_file = output_dir / "labeled_data.jsonl"
        print(f"Processing {input_file}...")
        process_file(input_file, output_file, classifier)
    else:
        print(f"No cleaned data found at {input_file}, skipping file processing")

    print("Intent labeling complete")


if __name__ == "__main__":
    main()
