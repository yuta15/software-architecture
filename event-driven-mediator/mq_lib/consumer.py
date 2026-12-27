"""Manual acknowledgement and consumer subscription lifecycle."""

from __future__ import annotations

from collections.abc import Callable
import logging
from threading import BoundedSemaphore, Condition, Lock, Thread, current_thread
from time import monotonic

from pika.spec import Basic, BasicProperties

from .connection import DEFAULT_TIMEOUT, MQChannel, _timeout

_logger = logging.getLogger(__name__)


class Delivery:
    """A received message with explicit, one-time ack/nack methods."""

    def __init__(
        self, channel: MQChannel, method: Basic.Deliver,
        properties: BasicProperties, body: bytes,
    ) -> None:
        self._channel = channel
        self._delivery_tag = method.delivery_tag
        self._settle_lock = Lock()
        self._settled = False
        self.exchange = method.exchange
        self.routing_key = method.routing_key
        self.properties = properties
        self.body = body

    def _settle(self, action: Callable[[], None]) -> None:
        with self._settle_lock:
            if self._settled:
                raise RuntimeError("delivery has already been acked or nacked")
            action()
            self._settled = True

    @property
    def settled(self) -> bool:
        with self._settle_lock:
            return self._settled

    def ack(self) -> None:
        self._settle(lambda: self._channel._channel.basic_ack(self._delivery_tag))

    def nack(self, *, requeue: bool = True) -> None:
        self._settle(
            lambda: self._channel._channel.basic_nack(
                self._delivery_tag, requeue=requeue,
            )
        )


class Consumer:
    """Consume one queue independently of its shared channel's lifetime."""

    def __init__(self, channel: MQChannel, queue: str, *, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.channel = channel
        self.queue = queue
        self.timeout = _timeout(timeout)
        self.consumer_tag: str | None = None
        self._callback_slot = BoundedSemaphore(1)
        self._lifecycle_lock = Lock()
        self._callbacks = Condition()
        self._callback_threads: set[Thread] = set()
        self._stopping = False

    def consume(self, callback: Callable[[Delivery], None]) -> MQChannel:
        """Start one subscription and return the shared channel handle."""
        def on_message(raw_channel, method, properties, body):
            delivery = Delivery(self.channel, method, properties, body)

            def run_callback() -> None:
                try:
                    callback(delivery)
                except Exception:
                    _logger.exception("consumer callback failed")
                    if not delivery.settled:
                        try:
                            delivery.nack(requeue=True)
                        except Exception:
                            _logger.exception("could not nack failed delivery")
                finally:
                    self._callback_slot.release()
                    with self._callbacks:
                        self._callback_threads.discard(current_thread())
                        self._callbacks.notify_all()

            with self._callbacks:
                if self._stopping or not self._callback_slot.acquire(blocking=False):
                    worker = None
                else:
                    worker = Thread(target=run_callback, name="mq-lib-consume", daemon=True)
                    self._callback_threads.add(worker)
            if worker is None:
                delivery.nack(requeue=True)
                return

            try:
                worker.start()
            except Exception:
                self._callback_slot.release()
                with self._callbacks:
                    self._callback_threads.discard(worker)
                    self._callbacks.notify_all()
                delivery.nack(requeue=True)
                raise

        with self._lifecycle_lock:
            if self.consumer_tag is not None:
                raise RuntimeError("consumer is already running")
            with self._callbacks:
                if self._stopping:
                    raise RuntimeError("consumer is still stopping")
            self.channel._channel.basic_qos(prefetch_count=1, timeout=self.timeout)
            self.consumer_tag = self.channel._channel.basic_consume(
                queue=self.queue,
                on_message_callback=on_message,
                auto_ack=False,
                timeout=self.timeout,
            )
        return self.channel

    def stop(self) -> MQChannel:
        """Cancel and drain this consumer before its channel may be closed.

        Raises TimeoutError when an active callback exceeds the timeout. In
        that case keep the channel open and call stop() again after it finishes.
        """
        deadline = monotonic() + self.timeout
        with self._callbacks:
            if current_thread() in self._callback_threads:
                raise RuntimeError("cannot stop a consumer from its callback")
        with self._lifecycle_lock:
            with self._callbacks:
                if self.consumer_tag is None and not self._stopping:
                    return self.channel
                self._stopping = True
            if self.consumer_tag is not None:
                self.channel._channel.basic_cancel(
                    self.consumer_tag, timeout=max(0.0, deadline - monotonic()),
                )
                self.consumer_tag = None
            if not self.channel._drain_callbacks(max(0.0, deadline - monotonic())):
                raise TimeoutError("consumer callbacks did not drain before timeout")
            with self._callbacks:
                if not self._callbacks.wait_for(
                    lambda: not self._callback_threads,
                    timeout=max(0.0, deadline - monotonic()),
                ):
                    raise TimeoutError("consumer callback did not finish before timeout")
                self._stopping = False
        return self.channel
