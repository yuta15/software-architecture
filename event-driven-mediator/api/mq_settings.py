import os

from mq_lib import MQChannel, declare_direct_queue


# Common
EXCHANGE_NAME = os.environ["EXCHANGE_NAME"]


# Mediator
MEDIATOR_QUEUE_NAME = os.getenv("MEDIATOR_QUEUE_NAME", "order_system.mediator")
MEDIATOR_ROUTING_KEY = os.getenv("MEDIATOR_ROUTING_KEY", MEDIATOR_QUEUE_NAME)

# Order
ORDERS_QUEUE_NAME = os.getenv("ORDERS_QUEUE_NAME", "order_system.orders")
ORDER_ROUTING_KEY = os.getenv("ORDER_ROUTING_KEY", ORDERS_QUEUE_NAME)

# Ship
SHIP_QUEUE_NAME = os.getenv("SHIP_QUEUE_NAME", "order_system.ship")
SHIP_ROUTING_KEY = os.getenv("SHIP_ROUTING_KEY", SHIP_QUEUE_NAME)

# Inventory
INVENTORY_QUEUE_NAME = os.getenv("INVENTORY_QUEUE_NAME", "order_system.inventory")
INVENTORY_ROUTING_KEY = os.getenv("INVENTORY_ROUTING_KEY", INVENTORY_QUEUE_NAME)

# Payment
PAYMENT_QUEUE_NAME = os.getenv("PAYMENT_QUEUE_NAME", "order_system.payment")
PAYMENT_ROUTING_KEY = os.getenv("PAYMENT_ROUTING_KEY", PAYMENT_QUEUE_NAME)


ROUTES = (
    (MEDIATOR_QUEUE_NAME, MEDIATOR_ROUTING_KEY),
    (ORDERS_QUEUE_NAME, ORDER_ROUTING_KEY),
    (SHIP_QUEUE_NAME, SHIP_ROUTING_KEY),
    (INVENTORY_QUEUE_NAME, INVENTORY_ROUTING_KEY),
    (PAYMENT_QUEUE_NAME, PAYMENT_ROUTING_KEY),
)


def initialize_mq(channel: MQChannel) -> None:
    for queue, routing_key in ROUTES:
        declare_direct_queue(channel, EXCHANGE_NAME, queue, routing_key)
