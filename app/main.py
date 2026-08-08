from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, HttpUrl
from typing import Optional, List
import pika
import json

app = FastAPI(
    title="Semantic Web Crawler",
    description="Monitors websites for semantic content changes",
    version="0.1.0"
)

class MonitorRequest(BaseModel):
    url: HttpUrl
    webhook_url: HttpUrl
    zones_to_watch: Optional[List[str]] = None

class MonitorResponse(BaseModel):
    status: str
    message: str


# DLQ Models
class DLQMessage(BaseModel):
    event: str
    url: str
    zone_name: str
    similarity_score: float
    sprt_state: str
    log_sum: float
    summary: str
    old_text: str
    new_text: str
    dlq_reason: str
    dlq_timestamp: str
    retry_count: int = 0
    last_retry_at: Optional[str] = None


class DLQStats(BaseModel):
    queue_name: str
    message_count: int
    consumer_count: int


class DLQPeekResponse(BaseModel):
    messages: List[DLQMessage]
    count: int


class RetryResponse(BaseModel):
    success: bool
    message: str


class PurgeResponse(BaseModel):
    purged_count: int
    message: str


DLQ_QUEUE = "webhook_dlq"

def publish_to_queue(message: dict):
    # Connect to RabbitMQ
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()

    # Create queue if it doesn't exist
    channel.queue_declare(queue='crawl_tasks', durable=True)

    # Publish the message
    channel.basic_publish(
        exchange='',
        routing_key='crawl_tasks',
        body=json.dumps(message),
        properties=pika.BasicProperties(
            delivery_mode=2  # makes message persistent
        )
    )

    connection.close()
    print(f"Published to queue: {message}")

@app.post("/monitor", response_model=MonitorResponse)
async def monitor(request: MonitorRequest):
    message = {
        "url": str(request.url),
        "webhook_url": str(request.webhook_url),
        "zones_to_watch": request.zones_to_watch
    }

    publish_to_queue(message)

    return MonitorResponse(
        status="queued",
        message="URL accepted and queued for monitoring"
    )

@app.get("/health")
async def health():
    return {"status": "ok"}


# DLQ Endpoints
@app.get("/dlq/stats", response_model=DLQStats)
async def get_dlq_stats():
    """Get statistics about the dead letter queue."""
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()
    queue = channel.queue_declare(queue=DLQ_QUEUE, durable=True, passive=True)
    connection.close()
    return DLQStats(
        queue_name=DLQ_QUEUE,
        message_count=queue.method.message_count,
        consumer_count=queue.method.consumer_count
    )


@app.get("/dlq/messages", response_model=DLQPeekResponse)
async def peek_dlq_messages(limit: int = 10):
    """Peek at messages in the DLQ without consuming them."""
    messages = []
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()

    for _ in range(limit):
        method, properties, body = channel.basic_get(queue=DLQ_QUEUE, auto_ack=False)
        if method:
            try:
                message = json.loads(body)
                message['_delivery_tag'] = method.delivery_tag
                messages.append(message)
            except json.JSONDecodeError:
                pass
        else:
            break

    # Requeue all fetched messages back to the queue
    for msg in messages:
        delivery_tag = msg.pop('_delivery_tag', None)
        channel.basic_publish(
            exchange='',
            routing_key=DLQ_QUEUE,
            body=json.dumps(msg),
            properties=pika.BasicProperties(delivery_mode=2)
        )
        if delivery_tag:
            channel.basic_nack(delivery_tag=delivery_tag, requeue=False)

    connection.close()
    return DLQPeekResponse(
        messages=[DLQMessage(**msg) for msg in messages],
        count=len(messages)
    )


@app.post("/dlq/messages/{delivery_tag}/retry", response_model=RetryResponse)
async def retry_dlq_message(delivery_tag: int):
    """Retry a specific message from the DLQ."""
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()

    # Get the message
    method, properties, body = channel.basic_get(queue=DLQ_QUEUE, auto_ack=False)
    if not method:
        connection.close()
        raise HTTPException(status_code=404, detail="No messages in DLQ")

    try:
        message = json.loads(body)
    except json.JSONDecodeError:
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        connection.close()
        raise HTTPException(status_code=500, detail="Invalid message format")

    # Check if this is the requested delivery tag
    if method.delivery_tag != delivery_tag:
        # Put it back and try to find the right one
        # For simplicity, we'll just nack and requeue
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        connection.close()
        raise HTTPException(status_code=404, detail=f"Message with delivery_tag {delivery_tag} not found")

    webhook_url = message.get('webhook_url')
    if not webhook_url:
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        connection.close()
        raise HTTPException(status_code=400, detail="No webhook_url in message")

    # Prepare payload for retry (remove DLQ metadata)
    retry_payload = {k: v for k, v in message.items()
                     if k not in ('dlq_reason', 'dlq_timestamp', 'retry_count', 'last_retry_at', 'webhook_url')}

    # Attempt delivery
    import httpx
    import asyncio
    retry_schedule = [5, 25, 125]
    success = False

    async with httpx.AsyncClient(timeout=30.0) as client:
        for attempt in range(3):
            try:
                response = await client.post(
                    webhook_url,
                    json=retry_payload,
                    headers={"Content-Type": "application/json"}
                )
                response.raise_for_status()
                success = True
                break
            except (httpx.HTTPError, httpx.TimeoutException) as e:
                if attempt < 2:
                    wait = retry_schedule[attempt]
                    print(f"  Retry attempt {attempt + 1}/3 failed: {e}. Waiting {wait}s...")
                    await asyncio.sleep(wait)
                else:
                    print(f"  Retry failed after 3 attempts: {e}")

    if success:
        # Acknowledge and remove from DLQ
        channel.basic_ack(delivery_tag=method.delivery_tag)
        connection.close()
        return RetryResponse(success=True, message="Webhook delivered successfully")
    else:
        # Increment retry count and requeue
        message['retry_count'] = message.get('retry_count', 0) + 1
        message['last_retry_at'] = __import__("datetime").datetime.utcnow().isoformat() + "Z"
        channel.basic_publish(
            exchange='',
            routing_key=DLQ_QUEUE,
            body=json.dumps(message),
            properties=pika.BasicProperties(delivery_mode=2)
        )
        channel.basic_ack(delivery_tag=method.delivery_tag)
        connection.close()
        return RetryResponse(success=False, message=f"Retry failed, requeued with retry_count={message['retry_count']}")


@app.delete("/dlq/messages/{delivery_tag}", response_model=RetryResponse)
async def delete_dlq_message(delivery_tag: int):
    """Delete a specific message from the DLQ."""
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()

    method, properties, body = channel.basic_get(queue=DLQ_QUEUE, auto_ack=False)
    if not method:
        connection.close()
        raise HTTPException(status_code=404, detail="No messages in DLQ")

    if method.delivery_tag != delivery_tag:
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        connection.close()
        raise HTTPException(status_code=404, detail=f"Message with delivery_tag {delivery_tag} not found")

    # Acknowledge to remove from queue (don't requeue)
    channel.basic_ack(delivery_tag=method.delivery_tag)
    connection.close()
    return RetryResponse(success=True, message="Message deleted from DLQ")


@app.delete("/dlq/purge", response_model=PurgeResponse)
async def purge_dlq():
    """Purge all messages from the DLQ."""
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()
    result = channel.queue_purge(queue=DLQ_QUEUE)
    connection.close()
    return PurgeResponse(
        purged_count=result.method.message_count,
        message=f"Purged {result.method.message_count} messages from DLQ"
    )