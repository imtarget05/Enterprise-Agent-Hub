---
name: enterprise-agent-hub
description: Build "Enterprise Agent Hub" — a multi-agent business automation platform with n8n-based department agents (Email, Calendar, Contact, Content, Web/Research, Data), an admin dashboard, Google Sheets as a live business knowledge base, a fine-tuned Qwen LLM with a full MLOps pipeline, and Docker-based deployment. Use this skill whenever the user asks to scaffold, extend, or write code for any part of this project — n8n workflow JSON, FastAPI/Node backend, Next.js dashboard, Qwen fine-tuning scripts, MLOps pipeline (training, tracking, serving, monitoring), Docker Compose, or integrations with Telegram/Zalo/Google Sheets. Also use when the user references "Agent Hub", "department agents", "Parent Agent", or asks to continue this specific project.
---

# Enterprise Agent Hub — Implementation Guide

This file is the source of truth for building this project. When asked to write code for
any piece below, read the relevant section, confirm assumptions briefly, then generate
real, runnable files (not pseudocode) into the repo.

## 1. System overview

```
Telegram / Zalo / Web Chat
        │
        ▼
   Parent Agent (n8n) ── routes by intent (NLP classification)
        │
 ┌──────┼────────┬─────────┬─────────┬──────────────┐
 ▼      ▼        ▼         ▼         ▼              ▼
Email  Calendar Contact  Content   Web/Research   Data Agent
Agent   Agent    Agent    Agent      Agent        (Sheets CRUD)
        │
        ▼
 Aggregator node (n8n) — merges Department Agent output + Qwen answer
        │
        ▼
 Response → Telegram/Zalo/Dashboard

Parallel core:
 Google Sheet (business KB) ──export──► MLOps pipeline ──► Fine-tuned Qwen
                                                              │
                                                     served via vLLM/Ollama
                                                              │
                                              called by Parent Agent + Aggregator
```

Admin Dashboard (Next.js) reads execution/log events from n8n + Postgres, shows Sheet
data, and manages the MLOps side (dataset upload, trigger fine-tune job, model version,
rollback).

## 2. Tech stack

| Layer | Choice |
|---|---|
| Workflow / agents | n8n (self-hosted) |
| LLM (per-agent) | GPT-4.1-mini / Claude / Gemini (mixed, per n8n workflow) |
| Core domain LLM | Qwen2.5-7B-Instruct, fine-tuned with LoRA/QLoRA |
| Model serving | vLLM (or Ollama for lighter demo) |
| Backend API | FastAPI (Python) |
| Frontend | Next.js + Tailwind + WebSocket |
| DB | PostgreSQL (n8n data, logs, users) |
| Cache/queue | Redis |
| Data source | Google Sheets API |
| Messaging | Telegram Bot API, Zalo OA API |
| MLOps | DVC or plain versioned exports, MLflow (tracking + registry), GitHub Actions (CI), Docker |
| Containerization | Docker Compose |

## 3. Repo structure to generate

```
enterprise-agent-hub/
├── n8n/
│   └── workflows/              # exported workflow JSON (Parent Agent + dept agents)
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI entrypoint
│   │   ├── routers/            # agents.py, sheets.py, mlops.py, auth.py
│   │   ├── services/           # google_sheets.py, telegram.py, zalo.py, qwen_client.py
│   │   └── db/                 # models.py (SQLAlchemy), session.py
│   └── requirements.txt
├── dashboard/                   # Next.js app
│   ├── app/
│   ├── components/
│   └── package.json
├── mlops/
│   ├── data/
│   │   ├── raw/                # exported Sheet + provider datasets
│   │   └── processed/          # cleaned/tokenized jsonl
│   ├── preprocessing/
│   │   ├── clean.py            # dedup, normalize text
│   │   ├── intent_labels.py    # NLP intent classification labeling
│   │   └── ner_extract.py      # entity extraction for Data Agent
│   ├── training/
│   │   ├── train_lora.py       # QLoRA fine-tune script (PEFT + transformers)
│   │   └── config.yaml
│   ├── tracking/
│   │   └── mlflow_setup.py
│   ├── serving/
│   │   ├── serve_vllm.sh
│   │   └── Dockerfile.serving
│   └── monitoring/
│       └── drift_check.py
├── docker-compose.yml
├── .env.example
└── README.md
```

## 4. Core AI/LLM layer + MLOps (this is the differentiator — implement carefully)

### 4.1 Data pipeline
- Source A: public/provider instruction dataset (e.g. an open Qwen-compatible instruction
  set) — store raw under `mlops/data/raw/provider/`.
- Source B: business data exported from Google Sheet + cleaned conversation logs —
  `mlops/data/raw/business/`.
- `preprocessing/clean.py`: dedup, strip PII where required, normalize to
  `{"instruction": ..., "input": ..., "output": ...}` jsonl.
- `preprocessing/intent_labels.py`: labels each business log line with the department
  intent (email/calendar/contact/content/research) — this doubles as training data for
  the Parent Agent's NLP router.
- `preprocessing/ner_extract.py`: extracts entities (customer name, date, product) so the
  Data Agent can write structured rows into the Sheet.
- Version datasets by folder date or with DVC if the user wants full lineage tracking.

### 4.2 Training
- `training/train_lora.py`: fine-tunes Qwen2.5-7B-Instruct using `transformers` +
  `peft` (LoRA/QLoRA, 4-bit via `bitsandbytes`) so it runs on a single consumer GPU.
- `training/config.yaml`: hyperparameters (rank, alpha, learning rate, epochs, dataset
  paths) — keep this external so retraining doesn't require code changes.
- Log every run (params, loss curves, eval metrics) to MLflow via `tracking/mlflow_setup.py`.
- Register the best checkpoint in the MLflow Model Registry with a version tag.

### 4.3 CI/CD for the model (the "MLOps" part specifically)
- GitHub Actions workflow triggered on: (a) manual dispatch from the dashboard, or
  (b) schedule (e.g. weekly) once the exported Sheet dataset has grown enough.
- Pipeline steps: pull latest dataset export → run preprocessing → run `train_lora.py`
  → run eval suite (held-out QA set, compare metrics vs currently-served model) →
  if improved, push new LoRA adapter to registry and flag for promotion.
- Promotion is a manual approve step in the dashboard (avoid silent auto-deploy of a
  worse model) — dashboard calls a `/mlops/promote` backend endpoint.

### 4.4 Serving
- `serving/serve_vllm.sh`: loads base Qwen2.5 + merges/loads the active LoRA adapter,
  exposes an OpenAI-compatible endpoint via vLLM.
- Backend `services/qwen_client.py` wraps this endpoint so n8n's Parent Agent and
  Aggregator node call it like any other LLM node.
- Keep the base model and adapters separate on disk so swapping versions doesn't require
  re-downloading the base weights.

### 4.5 Monitoring
- `monitoring/drift_check.py`: periodically samples recent production queries/answers,
  flags distribution drift (new intents not covered by training data) and logs latency +
  token cost per request.
- Dashboard "Fine-tune management" page surfaces: current served version, last training
  run metrics, drift alerts, and a rollback button (re-point `qwen_client.py` to a
  previous registered adapter version).

## 5. n8n workflows

- Keep the existing Parent Agent → Department Agent structure from the current workflow
  (Email/Calendar/Contact/Content Creator/Web/YouTube agents), each with its own Chat
  Model + Memory + Tool nodes.
- Add a **Data Agent** dedicated to Google Sheets CRUD (append/update rows from any other
  agent's output).
- Add an **Aggregator** node after Department Agents that also calls the fine-tuned Qwen
  endpoint and merges both answers before the final Telegram/Zalo response node.
- Emit a webhook event per node execution (agent name, status, duration, tokens) to the
  backend so the dashboard can show real-time status — this replaces building a custom
  agent-monitoring engine from scratch.

## 6. Admin dashboard

Pages to scaffold:
- `/agents` — live status table + timeline, sourced from the webhook events above via
  WebSocket.
- `/sheets` — read/write view of the Google Sheet business data.
- `/mlops` — dataset upload, trigger fine-tune run, model version list, metrics chart,
  promote/rollback buttons.
- `/logs` — conversation history per user/channel.
- `/users` — auth + role management.

## 7. Docker Compose skeleton

Generate a `docker-compose.yml` with services: `n8n`, `postgres`, `redis`,
`qwen-serving` (vLLM container, GPU passthrough), `backend` (FastAPI), `dashboard`
(Next.js), and optionally `mlflow` for the tracking server. Use named volumes for
Postgres data and model weights so re-running `docker compose up` doesn't re-download
the base model.

## 8. When generating code

- Always produce working, minimal-but-complete files — no `# TODO: implement this`
  placeholders for logic the user explicitly asked for.
- Pull secrets (API keys, tokens) from environment variables only; update `.env.example`
  whenever a new one is introduced.
- Prefer small, composable modules over one giant file, matching the repo structure above.
- If asked for "the training script" or "the dashboard mlops page" etc., check this file
  first for the expected inputs/outputs and folder location before writing.
