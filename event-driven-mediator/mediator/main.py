import threading
import os

from pydantic import ValidationError
from mq_lib import ConnectionManager, Consumer, Delivery, Publisher, declare_direct_queue

from mediator.models import Operation, MessageBody


# MQ接続情報
MQ_HOST = os.environ["MQ_HOST"]
MQ_PORT = os.environ["MQ_PORT"]
MQ_USERNAME = os.environ["MQ_USERNAME"]
MQ_PASSWORD = os.environ["MQ_PASSWORD"]
EXCHANGE_NAME = os.environ["EXCHANGE_NAME"]
MEDIATOR_QUEUE_NAME = os.getenv("MEDIATOR_QUEUE_NAME", "order_system.mediator")
MEDIATOR_ROUTING_KEY = os.environ["MEDIATOR_ROUTING_KEY"]

# ROUTING KEY一覧
ORDER_ROUTING_KEY = os.getenv("ORDER_ROUTING_KEY", "order_system.order")
PAYMENT_ROUTING_KEY = os.getenv("PAYMENT_ROUTING_KEY", "order_system.payment")
SHIP_ROUTING_KEY = os.getenv("SHIP_ROUTING_KEY", "order_system.ship")
INVENTORY_ROUTING_KEY = os.getenv("INVENTORY_ROUTING_KEY", "order_system.inventory")

# OperationとROUTING KEYのマッピング
MAPPING = {
    Operation.ORDER_REQUESTED: ORDER_ROUTING_KEY,
    Operation.ORDER_PAYMENT: PAYMENT_ROUTING_KEY,
    Operation.INVENTORY_RESERVATION: INVENTORY_ROUTING_KEY,
    Operation.PROCESS_SHIPMENT: SHIP_ROUTING_KEY,
}


def main():
    manager = ConnectionManager(MQ_HOST, int(MQ_PORT), MQ_USERNAME, MQ_PASSWORD)
    channel = None
    consumer = None
    try:
        channel = manager.generate_channel()
        declare_direct_queue(channel, EXCHANGE_NAME, MEDIATOR_QUEUE_NAME, MEDIATOR_ROUTING_KEY)
        publishers = {
            routing_key: Publisher(channel, EXCHANGE_NAME, routing_key)
            for routing_key in set(MAPPING.values())
        }
        consumer = Consumer(channel, MEDIATOR_QUEUE_NAME)
        consumer.consume(lambda delivery: mediate_message(delivery, publishers))
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        if consumer is not None:
            consumer.stop()
        try:
            if channel is not None:
                channel.close()
        finally:
            manager.close()


def mediate_message(delivery: Delivery, publishers: dict[str, Publisher]) -> None:
    """
    OPERATIONの内容を確認し適切あんQUEUEに配信する。
    """
    try:
        data = MessageBody.model_validate_json(delivery.body)
        routing_key = get_routing_key(data.operation)
    except (ValidationError, ValueError):
        delivery.nack(requeue=False)
        return

    print(f"Mediator処理開始: operation_id:{delivery.properties.correlation_id} operation:{data.operation}")
    try:
        result = publishers[routing_key].publish(
            delivery.body, properties=delivery.properties,
        )
        if result.confirmed:
            delivery.ack()
            print(f"Mediator処理完了: operation_id:{delivery.properties.correlation_id} operation:{data.operation}")
        else:
            delivery.nack(requeue=True)
    except Exception:
        if not delivery.settled:
            delivery.nack(requeue=True)


def get_routing_key(operation:Operation) -> str:
    if operation in MAPPING:
        return MAPPING[operation]
    raise ValueError("対応していないOperationです。")


if __name__ == "__main__":
    main()
