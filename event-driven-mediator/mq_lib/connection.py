"""Connection and channel lifecycles."""

from __future__ import annotations

from threading import Lock

import pika
from pika.adapters.thread_safe_connection import Channel, Connection

DEFAULT_TIMEOUT = 10.0


def _timeout(value: float) -> float:
    if not value > 0:
        raise ValueError("timeout must be greater than zero")
    return value


class MQChannel:
    """A shared channel handle; its connection belongs to ConnectionManager."""

    def __init__(self, channel: Channel, timeout: float) -> None:
        self._channel = channel
        self._timeout = timeout
        self._close_lock = Lock()
        self._closed = False

    def close(self) -> None:
        """Close only this channel, leaving its connection available."""
        with self._close_lock:
            if self._closed:
                return
            self._closed = True
        self._channel.close(timeout=self._timeout)

    def _drain_callbacks(self, timeout: float) -> bool:
        """Wait for callbacks queued on Pika's per-channel worker.

        Pika 1.5 exposes no public drain method. This pool is the same one
        that dispatches basic_consume callbacks, so draining it before closing
        the channel prevents a queued delivery from starting after stop().
        """
        return self._channel._consumer_work_pool.drain(timeout=timeout)


class ConnectionManager:
    """Own one RabbitMQ connection and create independent channel handles."""

    def __init__(
        self, host: str, port: int, username: str, password: str,
        *, timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._host = host
        self._port = int(port)
        self._username = username
        self._password = password
        self._timeout = _timeout(timeout)
        self._connection: Connection | None = None
        self._lock = Lock()
        self._closed = False

    def generate_channel(self) -> MQChannel:
        """Open a new channel, connecting on the first call."""
        with self._lock:
            if self._closed:
                raise RuntimeError("connection manager is closed")
            new_connection = self._connection is None
            if new_connection:
                parameters = pika.ConnectionParameters(
                    host=self._host,
                    port=self._port,
                    credentials=pika.PlainCredentials(self._username, self._password),
                    socket_timeout=self._timeout,
                    stack_timeout=self._timeout,
                    blocked_connection_timeout=self._timeout,
                )
                self._connection = pika.Connection(parameters, timeout=self._timeout)
            try:
                return MQChannel(self._connection.channel(timeout=self._timeout), self._timeout)
            except Exception:
                if new_connection:
                    try:
                        self._connection.close(timeout=self._timeout)
                    except Exception:
                        pass
                    self._connection = None
                raise

    def close(self) -> None:
        """Close the connection and all of its channels."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            connection = self._connection
            self._connection = None
        if connection is not None:
            connection.close(timeout=self._timeout)


