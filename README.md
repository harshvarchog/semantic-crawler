# Semantic Web Crawler and Change Detection Engine

Most page monitors alert you whenever the HTML changes. This one compares the **meaning** of each section of a page, and sends a webhook only when a statistical test says the change is real.

It renders pages in a real browser, splits them into named sections, turns each section into a vector embedding, and compares it with earlier crawls.

## How it works

```
POST /monitor -> RabbitMQ -> crawler worker -> PostgreSQL + pgvector
                                  |
                                  +-> change found -> LLM summary -> webhook
                                                                       |
                                                 3 failed attempts -> dead letter queue
```

1. **Queue:** FastAPI accepts a URL and a webhook address and puts a job on a durable RabbitMQ queue.
2. **Render:** a worker loads the page in headless Chromium with Playwright, so JavaScript-heavy pages work.
3. **Split:** the page is divided into zones using semantic HTML tags (`header`, `nav`, `main`, `article`, `section`, `aside`, `footer`) and headings. Zones are named after their heading, not their position.
4. **Embed:** each zone becomes a 384-dimension vector with `all-MiniLM-L6-v2`, stored in PostgreSQL with pgvector.
5. **Compare:** cosine similarity with the previous crawl feeds a Sequential Probability Ratio Test (SPRT) for that zone.
6. **Summarise and notify:** on a detected change, the Anthropic API writes a short summary, and the result is posted to your webhook.
7. **Handle failures:** a failed webhook is retried after 5 and 25 seconds. After three failed attempts it goes to a durable dead letter queue.

### Change detection settings

| Setting | Value |
|---|---|
| Target false positive rate (alpha) | 0.05 |
| Target false negative rate (beta) | 0.20 |
| Baseline | last 30 similarity scores for the zone |
| Cold start | no decision until a zone has 10 scores |

SPRT adds up evidence across crawls when a drop in similarity is ambiguous. A clear drop below the zone's usual range can trigger an alert in a single crawl.

## Tech stack

Python, FastAPI, Playwright, BeautifulSoup, sentence-transformers, PostgreSQL, pgvector, SQLAlchemy, RabbitMQ (pika), NumPy, SciPy, httpx, Anthropic API, pytest

## Running it locally

You need Python 3.10 or later and Docker.

```bash
git clone https://github.com/harshvarchog/semantic-crawler.git
cd semantic-crawler

# PostgreSQL and RabbitMQ
docker compose up -d postgres rabbitmq
docker compose exec postgres psql -U postgres -d semantic_crawler -c "CREATE EXTENSION IF NOT EXISTS vector;"

# Python environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install fastapi uvicorn SQLAlchemy psycopg2-binary pgvector pika playwright beautifulsoup4 sentence-transformers numpy scipy anthropic httpx python-dotenv pytest
playwright install chromium
```

Create a `.env` file:

```bash
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/semantic_crawler
ANTHROPIC_API_KEY=your_key_here
```

Create the tables, then start the API and the worker in separate terminals:

```bash
python -m app.models
uvicorn app.main:app --port 8000
python -m workers.crawler
```

## Using it

```bash
curl -X POST http://localhost:8000/monitor \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "webhook_url": "https://your-server.com/webhook"}'
```

Each request runs one crawl. Send it again, for example from a cron job, to build up the history the detector needs.

| Endpoint | Purpose |
|---|---|
| `POST /monitor` | Queue a crawl |
| `GET /health` | Health check |
| `GET /dlq/stats` | Number of failed deliveries waiting |
| `DELETE /dlq/purge` | Clear the dead letter queue |

Interactive docs are at `http://localhost:8000/docs`. Example webhook payload:

```json
{
  "event": "semantic_change_detected",
  "url": "https://example.com/pricing",
  "zone_name": "Pricing Plans",
  "similarity_score": 0.88,
  "sprt_state": "change_detected",
  "log_sum": 3.84,
  "summary": "The Basic plan price increased from $9 to $12 per month.",
  "old_text": "...",
  "new_text": "..."
}
```

## Tests

```bash
python -m pytest tests/
```

The tests cover zone extraction, embeddings and the SPRT engine. Two SPRT tests currently fail because of the first issue below.

## Known issues

- Very large drops in similarity are reported as `collecting` instead of `change_detected`, because the baseline probability underflows to zero.
- Messages in the dead letter queue don't include the webhook address, so the retry worker (`workers/dlq_worker.py`) and retry endpoint can't redeliver them yet.
- `zones_to_watch` is accepted by the API but not applied by the worker.
- RabbitMQ is always contacted on `localhost`, so the API and workers don't run inside Docker Compose yet.
- `requirements.txt` has conflicting version pins. Use the install command above.

## Project structure

```
app/
  main.py          API endpoints
  models.py        database tables
  embeddings.py    embeddings and cosine similarity
  sprt.py          change detection
  llm.py           change summaries
  webhook.py       delivery, retries and dead letter queue
workers/
  crawler.py       crawl worker
  dlq_worker.py    dead letter queue worker
tests/
```

More detail: [design notes](PROJECT.md) and [API reference](API.md).
