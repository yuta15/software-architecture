import importlib
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from pika import BasicProperties

from mq_lib import PublishStatus


ENV = {
    "MQ_HOST": "localhost",
    "MQ_PORT": "5672",
    "MQ_USERNAME": "test",
    "MQ_PASSWORD": "test",
    "EXCHANGE_NAME": "events",
    "MEDIATOR_ROUTING_KEY": "mediator",
    "ORDER_ROUTING_KEY": "orders",
    "INVENTORY_ROUTING_KEY": "inventory",
    "INVENTORY_QUEUE_NAME": "inventory",
    "DB_HOST": "localhost",
    "DB_PORT": "3306",
    "DB_USERNAME": "test",
    "DB_PASSWORD": "test",
    "DATABASE_NAME": "test",
}


class FakeDelivery:
    def __init__(self, body):
        self.body = body
        self.properties = BasicProperties(correlation_id="operation-1")
        self.settlement = None

    @property
    def settled(self):
        return self.settlement is not None

    def ack(self):
        self.settlement = ("ack",)

    def nack(self, *, requeue):
        self.settlement = ("nack", requeue)


class FakePublisher:
    def __init__(self, confirmed):
        self.confirmed = confirmed
        self.sent = []

    def publish(self, body, *, properties):
        self.sent.append((body, properties))
        return SimpleNamespace(confirmed=self.confirmed)


class MqIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, ENV):
            cls.mediator = importlib.import_module("mediator.main")
            cls.order = importlib.import_module("order.main")
            cls.inventory = importlib.import_module("inventory.main")

    def test_mediator_acks_only_after_confirmed_forward(self):
        route = self.mediator.ORDER_ROUTING_KEY
        body = b'{"operation":"ORDER_REQUESTED"}'
        for confirmed, expected in ((True, ("ack",)), (False, ("nack", True))):
            with self.subTest(confirmed=confirmed):
                delivery = FakeDelivery(body)
                publisher = FakePublisher(confirmed)
                self.mediator.mediate_message(delivery, {route: publisher})
                self.assertEqual(delivery.settlement, expected)
                self.assertEqual(publisher.sent, [(body, delivery.properties)])

    def test_order_acks_only_after_confirmed_inventory_publish(self):
        body = self.order.CreateOrderMessage(order_id=uuid4(), products=[]).model_dump_json()
        engine = SimpleNamespace(begin=lambda: _FakeTransaction())
        with patch.object(self.order, "ENGINE", engine), patch.object(
            self.order, "has_history", return_value=True,
        ):
            for confirmed, expected in ((True, ("ack",)), (False, ("nack", True))):
                with self.subTest(confirmed=confirmed):
                    delivery = FakeDelivery(body)
                    publisher = FakePublisher(confirmed)
                    self.order.order_request(delivery, publisher)
                    self.assertEqual(delivery.settlement, expected)
                    self.assertIs(publisher.sent[0][1], delivery.properties)

    def test_api_reports_publish_failure(self):
        from api.api import publish_or_unavailable

        publisher = SimpleNamespace(
            publish=lambda body, properties: SimpleNamespace(
                confirmed=False, status=PublishStatus.TIMEOUT,
            )
        )
        with self.assertRaises(HTTPException) as raised:
            publish_or_unavailable(publisher, "message", BasicProperties())
        self.assertEqual(raised.exception.status_code, 503)

    def test_api_binds_mediator_queue_to_publish_routing_key(self):
        with patch.dict(os.environ, ENV | {"MEDIATOR_ROUTING_KEY": "custom.mediator"}):
            settings = importlib.reload(importlib.import_module("api.mq_settings"))
        with patch.object(settings, "declare_direct_queue") as declare:
            settings.initialize_mq(object())
        self.assertEqual(declare.call_args_list[0].args[3], "custom.mediator")

    def test_inventory_update_uses_stock_count_and_string_product_id(self):
        class FakeConnection:
            def execute(self, query, parameters):
                self.query = str(query)
                self.parameters = parameters
                return SimpleNamespace(rowcount=1)

        conn = FakeConnection()
        product_id = uuid4()
        self.inventory.ensure_products(
            conn,
            [self.inventory.ReservationProducts(product_id=product_id, quantity=2)],
        )
        self.assertIn("stock_count >= :quantity", conn.query)
        self.assertEqual(conn.parameters[0]["product_id"], str(product_id))


class _FakeTransaction:
    def __enter__(self):
        return object()

    def __exit__(self, exc_type, exc_value, traceback):
        return False


if __name__ == "__main__":
    unittest.main()
