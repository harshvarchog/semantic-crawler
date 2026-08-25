# Semantic Web Crawler & Intelligent Change Detection Engine

A distributed system that monitors websites at the semantic zone level and fires alerts only when a statistically significant content change is detected — powered by SPRT hypothesis testing and chunk-level vector embeddings.

## Tech Stack
- Python, FastAPI, Playwright
- sentence-transformers, pgvector, PostgreSQL
- RabbitMQ, scipy, numpy, Anthropic Claude

## Status
✅ Stage 9 — All stages complete! LLM diff summarization, webhook delivery, retry logic, and DLQ management operational.

---

## 🚀 Quick Start (Docker Compose - Recommended)

The easiest way to run the entire stack:

1. **Set environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env and add your ANTHROPIC_API_KEY
   ```

2. **Start all services:**
   ```bash
   docker-compose up --build
   ```

   This starts:
   - PostgreSQL with pgvector extension
   - RabbitMQ (management UI at http://localhost:15672)
   - FastAPI server (http://localhost:8000)
   - Crawler worker
   - DLQ worker

---

## 📦 Local Setup (Without Docker)

### Prerequisites
- Python 3.10+
- PostgreSQL with pgvector extension
- RabbitMQ

### Installation

**On Windows:**
```cmd
setup.bat
```

**On Unix/macOS:**
```bash
./setup.sh
```

The setup script will:
- Create virtual environment
- Install dependencies
- Install Playwright Chromium browser
- Create .env from template

### Configure Environment

Edit `.env`:
```bash
DATABASE_URL=postgresql://postgres:password@localhost:5432/semantic_crawler
ANTHROPIC_API_KEY=sk-ant-xxx...
```

### Initialize Database

```bash
python -m app.models
```

### Run Services

Start each in a separate terminal (activate venv first):

```bash
# Terminal 1: API
uvicorn app.main:app --reload --port 8000

# Terminal 2: Crawler Worker
python -m workers.crawler

# Terminal 3: DLQ Worker
python -m workers.dlq_worker --run
```

---

## 📡 API Usage

### Monitor a URL

```bash
curl -X POST http://localhost:8000/monitor \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/pricing",
    "webhook_url": "https://your-endpoint.com/webhook",
    "zones_to_watch": ["Pricing", "Features"]
  }'
```

**Response:**
```json
{
  "status": "queued",
  "message": "URL accepted and queued for monitoring"
}
```

### Check DLQ Stats

```bash
curl http://localhost:8000/dlq/stats
```

### Peek at Failed Deliveries

```bash
curl http://localhost:8000/dlq/messages?limit=10
```

### Retry Failed Webhook

```bash
curl -X POST http://localhost:8000/dlq/messages/{delivery_tag}/retry
```

### Purge DLQ

```bash
curl -X DELETE http://localhost:8000/dlq/purge
```

---

## 🏗️ Architecture

The system splits pages into semantic zones, generates 384-dimensional embeddings, and uses Sequential Probability Ratio Testing (SPRT) to detect changes:

- **α = 0.05**: 5% false positive rate
- **β = 0.20**: 20% false negative rate
- **Baseline window**: Last 30 observations
- **Cold start**: Requires 10 observations before testing

When a change is detected:
1. LLM generates 2-3 sentence summary
2. Webhook delivered with exponential backoff (5s, 25s, 125s)
3. Failed deliveries route to DLQ
4. DLQ worker retries up to 3 more times

### Webhook Payload

When a change is detected, you'll receive:

```json
{
  "event": "semantic_change_detected",
  "url": "https://example.com/pricing",
  "zone_name": "Pricing Plans",
  "similarity_score": 0.72,
  "sprt_state": "change_detected",
  "log_sum": 3.84,
  "summary": "The Basic plan price increased from $9/mo to $12/mo. The Enterprise plan now includes unlimited API calls. A new Pro plan was added at $29/mo.",
  "old_text": "...",
  "new_text": "..."
}
```

---

## 🧪 Development

### Run Tests

```bash
pytest tests/
```

### Project Structure

```
semantic_crawler/
├── app/
│   ├── main.py           # FastAPI endpoints
│   ├── models.py         # Database models
│   ├── embeddings.py     # Vector generation
│   ├── sprt.py           # Statistical testing
│   ├── llm.py            # Claude summarization
│   └── webhook.py        # Delivery logic
├── workers/
│   ├── crawler.py        # Main worker
│   └── dlq_worker.py     # DLQ processor
├── tests/
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```

---

## 🔑 Key Features

- **Semantic Zone Detection**: Splits pages by HTML5 semantic tags and headings
- **JavaScript Rendering**: Full Playwright browser for SPA support
- **Statistical Rigor**: SPRT provides guaranteed false positive rates
- **LLM Summaries**: Human-readable change descriptions
- **Reliable Delivery**: Exponential backoff + DLQ + manual retry API
- **Production Ready**: Docker Compose, health checks, persistent queues

---

## 📊 Build Stages

- [x] Stage 1 — Git + GitHub setup
- [x] Stage 2 — FastAPI endpoint
- [x] Stage 3 — PostgreSQL + pgvector
- [x] Stage 4 — RabbitMQ + workers
- [x] Stage 5 — Playwright + chunker
- [x] Stage 6 — Embeddings + similarity
- [x] Stage 7 — SPRT engine
- [x] Stage 8 — LLM diff + webhook
- [x] Stage 9 — Retry logic + DLQ

---

## 📝 License

MIT
