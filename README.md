# Enterprise Agent Hub

Multi-agent business automation platform with n8n-based department agents, admin dashboard, Google Sheets as live business knowledge base, fine-tuned Qwen LLM with full MLOps pipeline, and Docker-based deployment.

## Architecture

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
 Aggregator node (n8n) ── merges Department Agent output + Qwen answer
        │
        ▼
 Response → Telegram/Zalo/Dashboard
```

Dashboard (Next.js) reads events from n8n + Postgres. Google Sheet data feeds MLOps pipeline for fine-tuning Qwen.

## Tech Stack

| Layer | Choice |
|-------|--------|
| Workflow | n8n (self-hosted) |
| LLM (per-agent) | GPT-4.1-mini / Claude / Gemini |
| Domain LLM | Qwen2.5-7B-Instruct (fine-tuned LoRA/QLoRA) |
| Model serving | vLLM / Ollama |
| Backend API | FastAPI (Python) |
| Frontend | Next.js + Tailwind + WebSocket |
| Database | PostgreSQL |
| Cache/Queue | Redis |
| Data source | Google Sheets API |
| Messaging | Telegram Bot API, Zalo OA API |
| MLOps | MLflow + GitHub Actions + Docker |
| Deployment | Docker Compose |

## Project Structure

```
enterprise-agent-hub/
├── n8n/workflows/          # n8n workflow JSONs (Parent Agent + 6 department agents + Aggregator)
├── backend/                # FastAPI backend
│   ├── app/
│   │   ├── main.py         # Entrypoint with routers, WebSocket, CORS
│   │   ├── routers/        # auth, agents, sheets, mlops
│   │   ├── services/       # google_sheets, telegram, zalo, qwen_client
│   │   └── db/             # models (SQLAlchemy), session
│   ├── requirements.txt
│   └── Dockerfile
├── dashboard/              # Next.js admin dashboard
│   ├── app/                # pages: /agents, /sheets, /mlops, /logs, /users
│   ├── components/         # Sidebar, AgentStatusCard, WebSocketProvider
│   ├── package.json
│   └── Dockerfile
├── mlops/                  # MLOps pipeline
│   ├── data/               # raw/provider, raw/business, processed
│   ├── preprocessing/      # clean.py, intent_labels.py, ner_extract.py
│   ├── training/           # train_lora.py, config.yaml
│   ├── tracking/           # mlflow_setup.py
│   ├── serving/            # serve_vllm.sh, Dockerfile.serving
│   └── monitoring/         # drift_check.py
├── .github/workflows/      # CI/CD pipeline
├── docker-compose.yml      # All services
├── .env.example
└── README.md
```

## Quick Start

### Prerequisites

- Docker & Docker Compose v2
- NVIDIA GPU with CUDA 12+ (for Qwen serving, optional)
- Telegram Bot Token (from @BotFather)
- Google Sheets API credentials
- Zalo OA credentials (optional)

### Setup

```bash
# 1. Clone
git clone <repo-url> && cd enterprise-agent-hub

# 2. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 3. Start all services
docker compose up -d

# 4. Import n8n workflows
# Open n8n at http://localhost:5678
# Import each workflow from n8n/workflows/
# Set webhook URLs and credentials
```

### Services

| Service | Port | URL |
|---------|------|-----|
| n8n | 5678 | http://localhost:5678 |
| Backend API | 8000 | http://localhost:8000 |
| Dashboard | 3000 | http://localhost:3000 |
| Qwen Serving | 8001 | http://localhost:8001/v1 |
| PostgreSQL | 5432 | internal |
| Redis | 6379 | internal |
| MLflow | 5000 | http://localhost:5000 |

## Agents

| Agent | Function |
|-------|----------|
| **Parent Agent** | NLP intent classification, routes messages to department agents |
| **Email Agent** | Send, read, search emails via Gmail |
| **Calendar Agent** | Create, view, update, delete calendar events |
| **Contact Agent** | CRUD contact management |
| **Content Agent** | Generate, rewrite, summarize content via LLM |
| **Web/Research Agent** | Web search, scrape, YouTube data |
| **Data Agent** | Google Sheets CRUD operations |
| **Aggregator** | Merges department agent + Qwen responses |

## MLOps Pipeline

```
Google Sheet ──export──► Preprocessing ──► QLoRA Training ──► Evaluation
                               │                    │               │
                               ▼                    ▼               ▼
                         clean.py +           train_lora.py     Compare vs
                         intent_labels.py    (PEFT + BnB)      served model
                         ner_extract.py                          │
                                                                  ▼
                                                           Promote if better
                                                                  │
                                                                  ▼
                                                          vLLM Serving
```

Trigger via: GitHub Actions (manual dispatch or weekly schedule) or Dashboard "Trigger Training" button.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /auth/register | Register user |
| POST | /auth/login | Login, get JWT |
| GET | /agents/status | Agent status list |
| GET | /agents/executions | Execution history |
| WS | /ws/dashboard | Real-time dashboard events |
| GET | /sheets/{name} | Read sheet data |
| POST | /sheets/{name} | Append sheet row |
| PUT | /sheets/{name}/{row} | Update sheet row |
| DELETE | /sheets/{name}/{row} | Delete sheet row |
| POST | /mlops/upload | Upload dataset |
| POST | /mlops/train | Trigger training |
| GET | /mlops/versions | List model versions |
| POST | /mlops/promote | Promote model version |
| POST | /mlops/rollback | Rollback model version |

## Environment Variables

See `.env.example` for all required variables. Key variables:

- `TELEGRAM_BOT_TOKEN` - Telegram bot token
- `ZALO_OA_TOKEN` - Zalo OA access token
- `GOOGLE_SHEETS_CREDENTIALS` - Google service account JSON
- `GOOGLE_SHEET_ID` - Google Sheet ID
- `QWEN_API_URL` - vLLM/Ollama endpoint URL
- `DATABASE_URL` - PostgreSQL connection string
- `JWT_SECRET` - JWT signing secret
