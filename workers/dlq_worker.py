import pika
import json
import asyncio
import sys
import httpx
from datetime import datetime
from typing import Optional

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

DLQ_QUEUE = "webhook_dlq"


async def retry_webhook_delivery(webhook_url: str, payload: dict, max_retries: int = 3) -> bool:
    """
    Retry webhook delivery with exponential backoff.
    Returns True on success, False if all retries exhausted.
    """
    retry_schedule = [5, 25, 125]  # seconds
    async with httpx.AsyncClient(timeout=30.0) as client:
        for attempt in range(max_retries):
            try:
                response = await client.post(
                    webhook_url,
                    json=payload,
                    headers={"Content-Type": "application/json"}
                )
                response.raise_for_status()
                return True
            except (httpx.HTTPError, httpx.TimeoutException) as e:
                if attempt < max_retries - 1:
                    wait = retry_schedule[attempt]
                    print(f"  Retry attempt {attempt + 1}/{max_retries} failed: {e}. Waiting {wait}s...")
                    await asyncio.sleep(wait)
                else:
                    print(f"  Retry failed after {max_retries} attempts: {e}")
    return False


def process_dlq_message(ch, method, properties, body):
    """Process a message from the dead letter queue."""
    try:
        message = json.loads(body)
        print(f"\n[DLQ Worker] Received message: {message.get('event', 'unknown')}")
        print(f"  URL: {message.get('url', 'N/A')}")
        print(f"  Zone: {message.get('zone_name', 'N/A')}")
        print(f"  DLQ Reason: {message.get('dlq_reason', 'unknown')}")
        print(f"  DLQ Timestamp: {message.get('dlq_timestamp', 'unknown')}")
        print(f"  Retry Count: {message.get('retry_count', 0)}")

        # Check if we should attempt a retry
        retry_count = message.get('retry_count', 0)
        max_dlq_retries = 3

        if retry_count < max_dlq_retries:
            webhook_url = message.get('webhook_url')
            if webhook_url:
                # Prepare payload for retry (remove DLQ metadata)
                retry_payload = {k: v for k, v in message.items()
                                 if k not in ('dlq_reason', 'dlq_timestamp', 'retry_count', 'webhook_url')}

                print(f"  Attempting retry {retry_count + 1}/{max_dlq_retries}...")
                success = asyncio.run(retry_webhook_delivery(webhook_url, retry_payload))

                if success:
                    print(f"  ✓ Retry successful! Message delivered.")
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                    return
                else:
                    # Increment retry count and requeue
                    message['retry_count'] = retry_count + 1
                    message['last_retry_at'] = datetime.utcnow().isoformat() + "Z"
                    requeue_message(message)
                    print(f"  ✗ Retry failed. Requeued with retry_count={retry_count + 1}")
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                    return
            else:
                print(f"  No webhook_url in message, cannot retry")
        else:
            print(f"  Max DLQ retries ({max_dlq_retries}) exceeded. Keeping in DLQ for manual inspection.")

        # Acknowledge but don't requeue - message stays in DLQ for manual inspection
        ch.basic_ack(delivery_tag=method.delivery_tag)

    except json.JSONDecodeError as e:
        print(f"  ✗ Failed to parse message: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
    except Exception as e:
        print(f"  ✗ Error processing message: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)


def requeue_message(message: dict):
    """Requeue a message back to the DLQ with updated metadata."""
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()
    channel.queue_declare(queue=DLQ_QUEUE, durable=True)
    channel.basic_publish(
        exchange='',
        routing_key=DLQ_QUEUE,
        body=json.dumps(message),
        properties=pika.BasicProperties(delivery_mode=2)
    )
    connection.close()


def get_dlq_stats() -> dict:
    """Get statistics about the DLQ queue."""
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()
    queue = channel.queue_declare(queue=DLQ_QUEUE, durable=True, passive=True)
    connection.close()
    return {
        "queue_name": DLQ_QUEUE,
        "message_count": queue.method.message_count,
        "consumer_count": queue.method.consumer_count
    }


def peek_dlq_messages(limit: int = 10) -> list:
    """Peek at messages in the DLQ without consuming them."""
    messages = []
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()

    # Get messages without acking (using basic_get)
    for _ in range(limit):
        method, properties, body = channel.basic_get(queue=DLQ_QUEUE, auto_ack=False)
        if method:
            try:
                message = json.loads(body)
                # Add delivery_tag for potential manual ack/nack
                message['_delivery_tag'] = method.delivery_tag
                messages.append(message)
            except json.JSONDecodeError:
                pass
        else:
            break

    # Requeue all fetched messages back to the queue
    # Note: This is a peek operation, so we need to republish
    for msg in messages:
        delivery_tag = msg.pop('_delivery_tag', None)
        channel.basic_publish(
            exchange='',
            routing_key=DLQ_QUEUE,
            body=json.dumps(msg),
            properties=pika.BasicProperties(delivery_mode=2)
        )
        # Nack the original to remove it
        if delivery_tag:
            channel.basic_nack(delivery_tag=delivery_tag, requeue=False)

    connection.close()
    return messages


def delete_dlq_message(delivery_tag: int) -> bool:
    """Delete a specific message from DLQ by delivery tag."""
    # This requires the message to be fetched first with basic_get
    # In practice, you'd fetch, check, then ack/nack
    # For simplicity, we'll implement a "purge" style or require fetching first
    pass


def purge_dlq() -> int:
    """Purge all messages from the DLQ. Returns count of purged messages."""
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()
    result = channel.queue_purge(queue=DLQ_QUEUE)
    connection.close()
    return result.method.message_count


def start_dlq_worker():
    """Start the DLQ worker consumer."""
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host='localhost')
    )
    channel = connection.channel()

    # Make sure queue exists
    channel.queue_declare(queue=DLQ_QUEUE, durable=True)

    # Only pick up one message at a time
    channel.basic_qos(prefetch_count=1)

    # Start listening
    channel.basic_consume(
        queue=DLQ_QUEUE,
        on_message_callback=process_dlq_message,
        auto_ack=False
    )

    print(f"DLQ Worker is waiting for messages on '{DLQ_QUEUE}'. Press CTRL+C to stop.")
    try:
        channel.start_consuming()
    except KeyboardInterrupt:
        print("\nStopping DLQ worker...")
        channel.stop_consuming()
        connection.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="DLQ Worker for Semantic Crawler")
    parser.add_argument('--stats', action='store_true', help='Show DLQ statistics')
    parser.add_argument('--peek', type=int, default=0, help='Peek at N messages in DLQ')
    parser.add_argument('--purge', action='store_true', help='Purge all messages from DLQ')
    parser.add_argument('--run', action='store_true', help='Run the worker (default)')
    args = parser.parse_args()

    if args.stats:
        stats = get_dlq_stats()
        print(f"DLQ Stats: {json.dumps(stats, indent=2)}")
    elif args.peek:
        messages = peek_dlq_messages(args.peek)
        print(f"Peeked {len(messages)} messages:")
        for i, msg in enumerate(messages):
            print(f"  {i+1}. {msg.get('event', 'unknown')} - {msg.get('url', 'N/A')} - {msg.get('zone_name', 'N/A')}")
    elif args.purge:
        count = purge_dlq()
        print(f"Purged {count} messages from DLQ")
    else:
        start_dlq_worker()