import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pika.spec import Basic, BasicProperties

from mq_lib import (
    ConnectionManager, Consumer, MQChannel, PublishStatus, Publisher,
    declare_direct_queue,
)


class FakeChannel:
    def __init__(self):
        self.published = []
        self.confirm_callbacks = []
        self.return_callbacks = []
        self.lock = threading.Lock()
        self.publish_event = threading.Event()
        self.consume_args = None
        self.settlements = []
        self._consumer_work_pool = SimpleNamespace(drain=lambda timeout: True)

    def confirm_delivery(self, callback, timeout):
        self.confirm_callbacks.append(callback)

    def add_on_return_callback(self, callback):
        self.return_callbacks.append(callback)

    def basic_publish(self, **kwargs):
        with self.lock:
            tag = len(self.published) + 1
            self.published.append(kwargs)
            kwargs["on_publish"](tag)
            self.publish_event.set()

    def basic_consume(self, **kwargs):
        self.consume_args = kwargs
        return "consumer-1"

    def basic_cancel(self, consumer_tag, *, timeout):
        self.cancel_args = (consumer_tag, timeout)

    def basic_qos(self, **kwargs):
        self.qos_args = kwargs

    def basic_ack(self, delivery_tag):
        if hasattr(self, "close_timeout"):
            raise RuntimeError("channel is closed")
        self.settlements.append(("ack", delivery_tag))

    def basic_nack(self, delivery_tag, *, requeue):
        self.settlements.append(("nack", delivery_tag, requeue))

    def exchange_declare(self, **kwargs):
        self.exchange_args = kwargs

    def queue_declare(self, **kwargs):
        self.queue_args = kwargs

    def queue_bind(self, **kwargs):
        self.bind_args = kwargs

    def close(self, *, timeout):
        self.close_timeout = timeout

    def confirm(self, tag, *, ack=True, multiple=False):
        method = Basic.Ack(tag, multiple) if ack else Basic.Nack(tag, multiple)
        self.confirm_callbacks[0](SimpleNamespace(method=method))

    def return_message(self, index):
        message = self.published[index]
        self.return_callbacks[0](
            self, Basic.Return(), message["properties"], message["body"]
        )


class MqLibTests(unittest.TestCase):
    def setUp(self):
        self.raw = FakeChannel()
        self.channel = MQChannel(self.raw, 1)

    def test_manager_reuses_connection_for_independent_channels(self):
        channels = [FakeChannel(), FakeChannel()]
        closed = []
        connection = SimpleNamespace(
            channel=lambda timeout: channels.pop(0),
            close=lambda timeout: closed.append(timeout),
        )
        manager = ConnectionManager("localhost", 5672, "app", "secret", timeout=2)
        with patch("mq_lib.connection.pika.Connection", return_value=connection) as connect:
            first = manager.generate_channel()
            second = manager.generate_channel()
        self.assertIsInstance(first, MQChannel)
        self.assertIsInstance(second, MQChannel)
        self.assertIsNot(first._channel, second._channel)
        self.assertEqual(connect.call_count, 1)
        args, kwargs = connect.call_args
        self.assertEqual(kwargs["timeout"], 2)
        self.assertEqual(args[0].host, "localhost")
        self.assertEqual(args[0].port, 5672)
        self.assertEqual(args[0].blocked_connection_timeout, 2)
        first.close()
        self.assertEqual(first._channel.close_timeout, 2)
        self.assertEqual(closed, [])
        manager.close()
        manager.close()
        self.assertEqual(closed, [2])
        with self.assertRaises(RuntimeError):
            manager.generate_channel()

    def test_manager_closes_new_connection_when_channel_open_fails(self):
        closed = []
        def fail(timeout):
            raise TimeoutError("channel open")
        connection = SimpleNamespace(
            channel=fail, close=lambda timeout: closed.append(timeout),
        )
        manager = ConnectionManager("localhost", 5672, "app", "secret", timeout=2)
        with patch("mq_lib.connection.pika.Connection", return_value=connection):
            with self.assertRaises(TimeoutError):
                manager.generate_channel()
        self.assertEqual(closed, [2])

    def test_declare_direct_queue_uses_raw_channel_inside_library(self):
        self.assertIs(
            declare_direct_queue(self.channel, "events", "orders", "orders", timeout=2),
            self.channel,
        )
        self.assertEqual(self.raw.exchange_args["exchange_type"], "direct")
        self.assertEqual(self.raw.queue_args["queue"], "orders")
        self.assertEqual(self.raw.bind_args["routing_key"], "orders")

    def test_publish_waits_for_confirm_and_keeps_user_properties(self):
        channel = self.raw
        publisher = Publisher(self.channel, "events", "orders", timeout=1)
        properties = BasicProperties(correlation_id="operation-1", headers={"user": "value"})
        result = []
        thread = threading.Thread(target=lambda: result.append(publisher.publish(b"hello", properties=properties)))
        thread.start()
        self.assertTrue(channel.publish_event.wait(1))
        self.assertTrue(thread.is_alive())
        channel.confirm(1)
        thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result[0].status, PublishStatus.CONFIRMED)
        self.assertTrue(result[0].confirmed)
        self.assertIs(result[0].channel, self.channel)
        self.assertEqual(properties.headers, {"user": "value"})
        self.assertEqual(channel.published[0]["exchange"], "events")
        self.assertEqual(channel.published[0]["routing_key"], "orders")
        self.assertTrue(channel.published[0]["mandatory"])

    def test_shared_channel_matches_return_to_correct_publish(self):
        channel = self.raw
        first = Publisher(self.channel, "events", "first", timeout=1)
        second = Publisher(self.channel, "events", "second", timeout=1)
        results = {}
        a = threading.Thread(target=lambda: results.update(first=first.publish(b"a")))
        b = threading.Thread(target=lambda: results.update(second=second.publish(b"b")))
        a.start()
        self.assertTrue(channel.publish_event.wait(1))
        b.start()
        deadline = time.monotonic() + 1
        while len(channel.published) < 2 and time.monotonic() < deadline:
            time.sleep(0.001)
        self.assertEqual(len(channel.published), 2)
        channel.return_message(1)
        channel.confirm(2, multiple=True)
        a.join(1)
        b.join(1)
        self.assertEqual(results["first"].status, PublishStatus.CONFIRMED)
        self.assertEqual(results["second"].status, PublishStatus.UNROUTABLE)
        self.assertEqual(len(channel.confirm_callbacks), 1)

    def test_forwarded_message_gets_a_new_internal_publish_id(self):
        publisher = Publisher(self.channel, "events", "next", timeout=1)
        properties = BasicProperties(
            correlation_id="operation-1",
            headers={"x-mq-lib-publish-id": "previous"},
        )
        result = []
        thread = threading.Thread(
            target=lambda: result.append(publisher.publish(b"forwarded", properties=properties)),
        )
        thread.start()
        self.assertTrue(self.raw.publish_event.wait(1))
        self.raw.confirm(1)
        thread.join(1)
        self.assertEqual(result[0].status, PublishStatus.CONFIRMED)
        self.assertEqual(properties.headers["x-mq-lib-publish-id"], "previous")
        sent = self.raw.published[0]["properties"]
        self.assertNotEqual(sent.headers["x-mq-lib-publish-id"], "previous")
        self.assertEqual(sent.correlation_id, "operation-1")

    def test_nack_and_timeout_are_visible(self):
        channel = self.raw
        publisher = Publisher(self.channel, "events", "orders", timeout=0.05)
        result = []
        thread = threading.Thread(target=lambda: result.append(publisher.publish(b"nack")))
        thread.start()
        self.assertTrue(channel.publish_event.wait(1))
        channel.confirm(1, ack=False)
        thread.join(1)
        self.assertEqual(result[0].status, PublishStatus.NACKED)
        self.assertFalse(result[0].confirmed)
        self.assertEqual(publisher.publish(b"late").status, PublishStatus.TIMEOUT)

    def test_blocked_publish_has_timeout_and_does_not_spawn_more_senders(self):
        class BlockedChannel(FakeChannel):
            def __init__(self):
                super().__init__()
                self.entered = threading.Event()
                self.release = threading.Event()
                self.calls = 0

            def basic_publish(self, **kwargs):
                self.calls += 1
                self.entered.set()
                self.release.wait(1)

        channel = BlockedChannel()
        publisher = Publisher(MQChannel(channel, 1), "events", "orders", timeout=0.02)
        try:
            self.assertEqual(publisher.publish(b"first").status, PublishStatus.TIMEOUT)
            self.assertTrue(channel.entered.is_set())
            self.assertEqual(publisher.publish(b"second").status, PublishStatus.TIMEOUT)
            self.assertEqual(channel.calls, 1)
        finally:
            channel.release.set()

    def test_consumer_uses_manual_ack_and_returns_channel(self):
        channel = self.raw
        consumer = Consumer(self.channel, "orders", timeout=3)
        deliveries = []
        handled = threading.Event()
        def handle(delivery):
            deliveries.append(delivery)
            handled.set()
        self.assertIs(consumer.consume(handle), self.channel)
        self.assertEqual(consumer.consumer_tag, "consumer-1")
        self.assertEqual(channel.qos_args["prefetch_count"], 1)
        self.assertEqual(channel.consume_args["queue"], "orders")
        self.assertFalse(channel.consume_args["auto_ack"])
        self.assertEqual(channel.consume_args["timeout"], 3)
        callback = channel.consume_args["on_message_callback"]
        callback(channel, SimpleNamespace(delivery_tag=7, exchange="events", routing_key="orders"), BasicProperties(), b"message")
        self.assertTrue(handled.wait(1))
        self.assertEqual(deliveries[0].body, b"message")
        deliveries[0].ack()
        self.assertEqual(channel.settlements, [("ack", 7)])
        with self.assertRaises(RuntimeError):
            deliveries[0].nack()
        handled.clear()
        callback(channel, SimpleNamespace(delivery_tag=8, exchange="events", routing_key="orders"), BasicProperties(), b"other")
        self.assertTrue(handled.wait(1))
        deliveries[1].nack(requeue=False)
        self.assertEqual(channel.settlements[-1], ("nack", 8, False))

    def test_consumer_stop_does_not_close_shared_channel(self):
        shared = MQChannel(self.raw, 2)
        consumer = Consumer(shared, "orders", timeout=3)
        consumer.consume(lambda delivery: None)
        with self.assertRaises(RuntimeError):
            consumer.consume(lambda delivery: None)
        self.assertIs(consumer.stop(), shared)
        self.assertEqual(self.raw.cancel_args[0], "consumer-1")
        self.assertGreater(self.raw.cancel_args[1], 0)
        self.assertLessEqual(self.raw.cancel_args[1], 3)
        self.assertIsNone(consumer.consumer_tag)
        self.assertFalse(hasattr(self.raw, "close_timeout"))
        consumer.stop()
        shared.close()
        self.assertEqual(self.raw.close_timeout, 2)

    def test_stop_waits_for_running_callback_before_channel_close(self):
        entered = threading.Event()
        release = threading.Event()
        consumer = Consumer(self.channel, "orders", timeout=1)

        def handle(delivery):
            entered.set()
            release.wait(1)
            delivery.ack()

        consumer.consume(handle)
        self.raw.consume_args["on_message_callback"](
            self.raw,
            SimpleNamespace(delivery_tag=9, exchange="events", routing_key="orders"),
            BasicProperties(), b"input",
        )
        self.assertTrue(entered.wait(1))
        finished = threading.Event()
        stopper = threading.Thread(target=lambda: (consumer.stop(), finished.set()))
        stopper.start()
        self.assertFalse(finished.wait(0.02))
        self.assertFalse(hasattr(self.raw, "close_timeout"))
        release.set()
        self.assertTrue(finished.wait(1))
        stopper.join(1)
        self.channel.close()
        self.assertEqual(self.raw.settlements, [("ack", 9)])

    def test_stop_timeout_keeps_consumer_draining_until_retry(self):
        entered = threading.Event()
        release = threading.Event()
        consumer = Consumer(self.channel, "orders", timeout=0.02)

        def handle(delivery):
            entered.set()
            release.wait(1)
            delivery.ack()

        consumer.consume(handle)
        self.raw.consume_args["on_message_callback"](
            self.raw,
            SimpleNamespace(delivery_tag=10, exchange="events", routing_key="orders"),
            BasicProperties(), b"input",
        )
        self.assertTrue(entered.wait(1))
        with self.assertRaises(TimeoutError):
            consumer.stop()
        self.assertFalse(hasattr(self.raw, "close_timeout"))
        release.set()
        consumer.stop()
        self.assertEqual(self.raw.settlements, [("ack", 10)])

    def test_stop_waits_for_pika_delivery_queue(self):
        drained = []
        self.raw._consumer_work_pool.drain = lambda timeout: drained.append(timeout) or False
        consumer = Consumer(self.channel, "orders", timeout=0.02)
        consumer.consume(lambda delivery: delivery.ack())
        with self.assertRaises(TimeoutError):
            consumer.stop()
        self.assertEqual(len(drained), 1)
        self.assertFalse(hasattr(self.raw, "close_timeout"))
        self.raw._consumer_work_pool.drain = lambda timeout: True
        consumer.stop()

    def test_consumer_callback_can_wait_for_publish_on_shared_channel(self):
        channel = self.raw
        publisher = Publisher(self.channel, "events", "next", timeout=1)
        consumer = Consumer(self.channel, "orders")
        results = []
        completed = threading.Event()
        def handle(delivery):
            results.append(publisher.publish(b"next"))
            delivery.ack()
            completed.set()
        consumer.consume(handle)
        channel.consume_args["on_message_callback"](
            channel,
            SimpleNamespace(delivery_tag=5, exchange="events", routing_key="orders"),
            BasicProperties(), b"input",
        )
        self.assertTrue(channel.publish_event.wait(1))
        channel.confirm(1)
        self.assertTrue(completed.wait(1))
        self.assertEqual(results[0].status, PublishStatus.CONFIRMED)
        self.assertEqual(channel.settlements, [("ack", 5)])


if __name__ == "__main__":
    unittest.main()
