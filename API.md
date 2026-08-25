# API Documentation

Complete reference for the Semantic Web Crawler API endpoints.

## Base URL

```
http://localhost:8000
```

---

## Endpoints

### 1. POST /monitor

Submit a URL for semantic monitoring.

**Request:**
```bash
curl -X POST http://localhost:8000/monitor \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com",
    "webhook_url": "https://your-server.com/webhook",
    "zones_to_watch": ["Pricing", "Features"]
  }'
```

**Request Body:**
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| url | string (URL) | Yes | The webpage to monitor |
| webhook_url | string (URL) | Yes | Where to send change notifications |
| zones_to_watch | array[string] | No | Specific zone names to monitor. Omit to monitor all zones |

**Response:** `200 OK`
```json
{
  "status": "queued",
  "message": "URL accepted and queued for monitoring"
}
```

**Example with httpx (Python):**
```python
import httpx

response = httpx.post(
    "http://localhost:8000/monitor",
    json={
        "url": "https://stripe.com/pricing",
        "webhook_url": "https://myapp.com/webhooks/stripe-pricing",
        "zones_to_watch": ["Pricing", "Plans"]
    }
)
print(response.json())
```

---

### 2. GET /health

Health check endpoint.

**Request:**
```bash
curl http://localhost:8000/health
```

**Response:** `200 OK`
```json
{
  "status": "ok"
}
```

---

### 3. GET /dlq/stats

Get statistics about the dead letter queue.

**Request:**
```bash
curl http://localhost:8000/dlq/stats
```

**Response:** `200 OK`
```json
{
  "queue_name": "webhook_dlq",
  "message_count": 3,
  "consumer_count": 1
}
```

---

### 4. GET /dlq/messages

Peek at messages in the DLQ without consuming them.

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| limit | integer | 10 | Maximum number of messages to return |

**Request:**
```bash
curl "http://localhost:8000/dlq/messages?limit=5"
```

**Response:** `200 OK`
```json
{
  "messages": [
    {
      "event": "semantic_change_detected",
      "url": "https://example.com",
      "zone_name": "Pricing",
      "similarity_score": 0.68,
      "sprt_state": "change_detected",
      "log_sum": 4.2,
      "summary": "The basic plan price increased from $10 to $15.",
      "old_text": "Basic Plan: $10/month",
      "new_text": "Basic Plan: $15/month",
      "dlq_reason": "webhook_delivery_failed_after_retries",
      "dlq_timestamp": "2026-08-25T12:30:00Z",
      "retry_count": 0,
      "last_retry_at": null
    }
  ],
  "count": 1
}
```

---

### 5. POST /dlq/messages/{delivery_tag}/retry

Retry delivery of a specific DLQ message.

**Path Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| delivery_tag | integer | RabbitMQ delivery tag from the DLQ message |

**Request:**
```bash
curl -X POST http://localhost:8000/dlq/messages/1/retry
```

**Response:** `200 OK` (Success)
```json
{
  "success": true,
  "message": "Webhook delivered successfully"
}
```

**Response:** `200 OK` (Failure)
```json
{
  "success": false,
  "message": "Retry failed, requeued with retry_count=1"
}
```

---

### 6. DELETE /dlq/messages/{delivery_tag}

Delete a specific message from the DLQ.

**Path Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| delivery_tag | integer | RabbitMQ delivery tag |

**Request:**
```bash
curl -X DELETE http://localhost:8000/dlq/messages/1
```

**Response:** `200 OK`
```json
{
  "success": true,
  "message": "Message deleted from DLQ"
}
```

---

### 7. DELETE /dlq/purge

Purge all messages from the DLQ.

**Request:**
```bash
curl -X DELETE http://localhost:8000/dlq/purge
```

**Response:** `200 OK`
```json
{
  "purged_count": 5,
  "message": "Purged 5 messages from DLQ"
}
```

---

## Webhook Payload

When a semantic change is detected, your webhook endpoint will receive a POST request with this payload:

```json
{
  "event": "semantic_change_detected",
  "url": "https://example.com/pricing",
  "zone_name": "Pricing Plans",
  "similarity_score": 0.72,
  "sprt_state": "change_detected",
  "log_sum": 3.84,
  "summary": "The Basic plan price increased from $9/mo to $12/mo. The Enterprise plan now includes unlimited API calls. A new Pro plan was added at $29/mo.",
  "old_text": "Pricing Plans\nBasic: $9/mo - 100 API calls...",
  "new_text": "Pricing Plans\nBasic: $12/mo - 100 API calls..."
}
```

**Webhook Response:**

Your endpoint should respond with any `2xx` status code to acknowledge receipt. If your endpoint returns an error status or times out, the system will retry with exponential backoff (5s, 25s, 125s) before routing to the DLQ.

**Example Webhook Handler (Python/FastAPI):**
```python
from fastapi import FastAPI, Request

app = FastAPI()

@app.post("/webhook")
async def handle_change(request: Request):
    payload = await request.json()
    
    print(f"Change detected in {payload['zone_name']}")
    print(f"Summary: {payload['summary']}")
    print(f"Similarity: {payload['similarity_score']}")
    
    # Your custom logic here
    # - Send Slack notification
    # - Update dashboard
    # - Trigger workflow
    
    return {"status": "received"}
```

---

## Error Responses

All endpoints may return the following error responses:

**400 Bad Request**
```json
{
  "detail": "Validation error message"
}
```

**404 Not Found**
```json
{
  "detail": "No messages in DLQ"
}
```

**500 Internal Server Error**
```json
{
  "detail": "Invalid message format"
}
```

---

## OpenAPI / Swagger Documentation

Interactive API documentation is available at:

```
http://localhost:8000/docs
```

Alternative ReDoc documentation:

```
http://localhost:8000/redoc
```
