"""Synchronous publish confirmation on a shared channel."""

from __future__ import annotations

from copy import copy
from dataclasses import dataclass, field
from enum import Enum
from threading import BoundedSemaphore, Event, Lock, Thread
from time import monotonic
from uuid import uuid4
from weakref import WeakKeyDictionary

import pika
from pika.adapters.thread_safe_connection import Channel
from pika.spec import Basic, BasicProperties

from .connection import DEFAULT_TIMEOUT, MQChannel, _timeout

_PUBLISH_ID_HEADER = "x-mq-lib-publish-id"


class PublishStatus(Enum):
    CONFIRMED = "confirmed"
    UNROUTABLE = "unroutable"
    NACKED = "nacked"
    TIMEOUT = "timeout"
    ERROR = "error"


@dataclass(frozen=True)
class PublishResult:
    channel: MQChannel
    status: PublishStatus
    error: Exception | None = None

    @property
    def confirmed(self) -> bool:
        """True only when the broker confirmed a routable message."""
        return self.status is PublishStatus.CONFIRMED


@dataclass
class _Pending:
    done: Event = field(default_factory=Event)
    tag: int | None = None
    returned: bool = False
    status: PublishStatus | None = None


class _ChannelState:
    def __init__(self, channel: Channel, timeout: float) -> None:
        self.lock = Lock()
        # A stuck Pika back-pressure wait must not create unlimited threads.
        self.send_slot = BoundedSemaphore(1)
        self.by_id: dict[str, _Pending] = {}
        self.by_tag: dict[int, str] = {}
        channel.add_on_return_callback(self._on_return)
        channel.confirm_delivery(self._on_confirm, timeout=timeout)

    def discard(self, publish_id: str) -> None:
        with self.lock:
            pending = self.by_id.pop(publish_id, None)
            if pending is not None and pending.tag is not None:
                self.by_tag.pop(pending.tag, None)

    def on_publish(self, publish_id: str, tag: int) -> None:
        with self.lock:
            pending = self.by_id.get(publish_id)
            if pending is not None:
                pending.tag = tag
                self.by_tag[tag] = publish_id

    def _on_return(
        self, channel: Channel, method: Basic.Return,
        properties: BasicProperties, body: bytes,
    ) -> None:
        publish_id = (properties.headers or {}).get(_PUBLISH_ID_HEADER)
        with self.lock:
            pending = self.by_id.get(publish_id)
            if pending is not None:
                pending.returned = True

    def _on_confirm(self, method_frame: pika.frame.Method) -> None:
        method = method_frame.method
        with self.lock:
            tags = (
                [tag for tag in self.by_tag if tag <= method.delivery_tag]
                if method.multiple else [method.delivery_tag]
            )
            for tag in tags:
                publish_id = self.by_tag.pop(tag, None)
                pending = self.by_id.get(publish_id)
                if pending is None:
                    continue
                if isinstance(method, Basic.Nack):
                    pending.status = PublishStatus.NACKED
                elif pending.returned:
                    pending.status = PublishStatus.UNROUTABLE
                else:
                    pending.status = PublishStatus.CONFIRMED
                pending.done.set()


_states: WeakKeyDictionary[Channel, _ChannelState] = WeakKeyDictionary()
_states_lock = Lock()


def _state_for(channel: Channel, timeout: float) -> _ChannelState:
    with _states_lock:
        state = _states.get(channel)
        if state is None:
            state = _ChannelState(channel, timeout)
            _states[channel] = state
        return state


class Publisher:
    """Publish messages to one exchange and routing key via a shared Channel."""

    def __init__(
        self, channel: MQChannel, exchange: str, routing_key: str,
        *, timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.channel = channel
        self.exchange = exchange
        self.routing_key = routing_key
        self.timeout = _timeout(timeout)
        self._state = _state_for(channel._channel, self.timeout)

    def publish(
        self, body: bytes | str, *, properties: BasicProperties | None = None,
        timeout: float | None = None,
    ) -> PublishResult:
        """Wait for the broker's confirm; TIMEOUT means delivery is unknown.

        A small thread bounds the call to Pika's basic_publish, whose own
        back-pressure wait has no per-call timeout. Never retry a TIMEOUT
        blindly: the broker may still receive that publish later.
        """
        wait = self.timeout if timeout is None else _timeout(timeout)
        deadline = monotonic() + wait
        publish_id = uuid4().hex
        outgoing = copy(properties) if properties is not None else BasicProperties()
        outgoing.headers = dict(outgoing.headers or {})
        outgoing.headers[_PUBLISH_ID_HEADER] = publish_id

        if not self._state.send_slot.acquire(timeout=max(0.0, deadline - monotonic())):
            return PublishResult(self.channel, PublishStatus.TIMEOUT)

        pending = _Pending()
        with self._state.lock:
            self._state.by_id[publish_id] = pending

        sent = Event()
        errors: list[Exception] = []

        def send() -> None:
            try:
                self.channel._channel.basic_publish(
                    exchange=self.exchange,
                    routing_key=self.routing_key,
                    body=body,
                    properties=outgoing,
                    mandatory=True,
                    on_publish=lambda tag: self._state.on_publish(publish_id, tag),
                )
            except Exception as exc:
                errors.append(exc)
            finally:
                self._state.send_slot.release()
                sent.set()

        try:
            Thread(target=send, name="mq-lib-publish", daemon=True).start()
        except Exception as exc:
            self._state.send_slot.release()
            self._state.discard(publish_id)
            return PublishResult(self.channel, PublishStatus.ERROR, exc)
        try:
            if not sent.wait(max(0.0, deadline - monotonic())):
                return PublishResult(self.channel, PublishStatus.TIMEOUT)
            if errors:
                return PublishResult(self.channel, PublishStatus.ERROR, errors[0])
            if not pending.done.wait(max(0.0, deadline - monotonic())):
                return PublishResult(self.channel, PublishStatus.TIMEOUT)
            assert pending.status is not None
            return PublishResult(self.channel, pending.status)
        finally:
            self._state.discard(publish_id)


