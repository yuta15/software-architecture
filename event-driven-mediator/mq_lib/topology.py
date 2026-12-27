"""Exchange, queue, and binding declarations."""

from .connection import DEFAULT_TIMEOUT, MQChannel, _timeout


def declare_queue(
    channel: MQChannel, queue: str,
    *, durable: bool = True, timeout: float = DEFAULT_TIMEOUT,
) -> MQChannel:
    """Declare one queue without changing its bindings."""
    channel._channel.queue_declare(
        queue=queue, durable=durable, timeout=_timeout(timeout),
    )
    return channel


def declare_direct_queue(
    channel: MQChannel, exchange: str, queue: str, routing_key: str,
    *, durable: bool = True, timeout: float = DEFAULT_TIMEOUT,
) -> MQChannel:
    """Declare a direct exchange, a queue, and their binding."""
    timeout = _timeout(timeout)
    raw = channel._channel
    raw.exchange_declare(
        exchange=exchange, exchange_type="direct", durable=durable, timeout=timeout,
    )
    declare_queue(channel, queue, durable=durable, timeout=timeout)
    raw.queue_bind(queue=queue, exchange=exchange, routing_key=routing_key, timeout=timeout)
    return channel


