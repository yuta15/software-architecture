import threading
import os

import pika
from pika.adapters.thread_safe_connection import Channel
from pika.spec import Basic, BasicProperties
from pydantic import ValidationError

from models import Operation, MessageBody


# MQ接続情報
MQ_HOST = os.environ["MQ_HOST"]
MQ_PORT = os.environ["MQ_PORT"]
MQ_USERNAME = os.environ["MQ_USERNAME"]
MQ_PASSWORD = os.environ["MQ_PASSWORD"]
EXCHANGE_NAME = os.environ["EXCHANGE_NAME"]
MEDIATOR_QUEUE_NAME = os.environ["MEDIATOR_QUEUE_NAME"]

# ROUTING KEY一覧
ORDER_ROUTING_KEY = os.environ["ORDER_ROUTING_KEY"]
PAYMENT_ROUTING_KEY = os.environ["PAYMENT_ROUTING_KEY"]
SHIP_ROUTING_KEY = os.environ["SHIP_ROUTING_KEY"]
INVENTORY_ROUTING_KEY = os.environ["INVENTORY_ROUTING_KEY"]

# OperationとROUTING KEYのマッピング
MAPPING = {
    Operation.ORDER_REQUESTED: ORDER_ROUTING_KEY,
    Operation.ORDER_PAYMENT: PAYMENT_ROUTING_KEY,
    Operation.INVENTORY_RESERVATION: INVENTORY_ROUTING_KEY,
    Operation.PROCESS_SHIPMENT: SHIP_ROUTING_KEY,
}


def main():
    credential = pika.PlainCredentials(username=MQ_USERNAME, password=MQ_PASSWORD)
    params = pika.ConnectionParameters(host=MQ_HOST, port=int(MQ_PORT), credentials=credential)
    connection = pika.Connection(parameters=params)

    channel = connection.channel()
    channel.basic_qos(prefetch_count=100)
    channel.basic_consume(
        queue=MEDIATOR_QUEUE_NAME,
        on_message_callback=mediate_message,
        auto_ack=False
    )

    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        connection.close()


def mediate_message(channel:Channel, method:Basic.Deliver, properties:BasicProperties, body:bytes) -> None:
    """
    OPERATIONの内容を確認し適切あんQUEUEに配信する。
    """
    try:
        data = MessageBody.model_validate_json(body)
        routing_key = get_routing_key(data.operation)

        channel.basic_publish(exchange=EXCHANGE_NAME, routing_key=routing_key, body=body)
        channel.basic_ack(delivery_tag=method.delivery_tag)

    except ValidationError:
        print("不正なメッセージに設定されています")
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    except NotImplementedError:
        print("対応していないOrderが要求されました")
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def get_routing_key(operation:Operation) -> str:
    if operation in MAPPING:
        return MAPPING[operation]
    raise ValueError("対応していないOperationです。")


if __name__ == "__main__":
    main()