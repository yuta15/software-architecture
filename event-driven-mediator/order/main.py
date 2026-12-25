import datetime
from sqlalchemy import URL, create_engine, text, exc, bindparam
import threading
import os

import pika
from pika.adapters.thread_safe_connection import Channel
from pika.spec import Basic, BasicProperties
from pydantic import ValidationError

from models import CreateOrderMessage, InventoryMessage, ReservationProducts


# DBグローバル変数
DB_HOST = os.environ["DB_HOST"]
DB_PORT = os.environ["DB_PORT"]
DB_USERNAME = os.environ["DB_USERNAME"]
DB_PASSWORD = os.environ["DB_PASSWORD"]
DATABASE_NAME = os.environ["DATABASE_NAME"]
DB_URL = URL.create(
    drivername="mysql+pymysql",
    username=DB_USERNAME,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=int(DB_PORT),
    database=DATABASE_NAME
)
ENGINE = create_engine(DB_URL)

# MQ接続情報
MQ_HOST = os.environ["MQ_HOST"]
MQ_PORT = os.environ["MQ_PORT"]
MQ_USERNAME = os.environ["MQ_USERNAME"]
MQ_PASSWORD = os.environ["MQ_PASSWORD"]
EXCHANGE_NAME = os.environ["EXCHANGE_NAME"]
ORDER_QUEUE_NAME = os.environ["ORDER_QUEUE_NAME"]

# ROUTING KEY一覧
INVENTORY_ROUTING_KEY = os.environ["INVENTORY_ROUTING_KEY"]


def main():
    credential = pika.PlainCredentials(username=MQ_USERNAME, password=MQ_PASSWORD)
    params = pika.ConnectionParameters(host=MQ_HOST, port=int(MQ_PORT), credentials=credential)
    connection = pika.Connection(parameters=params)

    channel = connection.channel()
    channel.basic_qos(prefetch_count=100)
    channel.basic_consume(
        queue=ORDER_QUEUE_NAME,
        on_message_callback=order_request,
        auto_ack=False
    )

    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        connection.close()


def order_request(
        channel:Channel,
        method:Basic.Deliver,
        properties:BasicProperties,
        body:bytes
    ) -> None:
    try:
        data = CreateOrderMessage.model_validate_json(body)
        with ENGINE.begin() as conn:
            try:
                if not exist_order(conn, data.order_id):
                    insert_order(conn, data)
                
                if not exsit_order_items(conn, data.order_id, [product.product_id for product in data.products]):
                    insert_order_items(conn, data)

            except exc.IntegrityError:
                print("重複スキップ. 処理は継続")

        channel.basic_publish(
            exchange=EXCHANGE_NAME,
            routing_key=INVENTORY_ROUTING_KEY,
            body=InventoryMessage(reservation_products=[
                ReservationProducts(product_id=product.product_id, quantity=product.quantity)
                for product in data.products
                ]
            ).model_dump_json()
        )
        channel.basic_ack(delivery_tag=method.delivery_tag)

    except ValidationError:
        print("不正なメッセージを受け入れました。")
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    except Exception:
        # 不正な値以外のエラーは一旦再度受け入れる方針
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)


def exist_order(conn, operation_id, operation) -> bool:
    query

def insert_order(conn, data:CreateOrderMessage) -> None:
    order_query = text(
        """
        INSERT INTO orders (id, ordered_date, status)
        VALUES (:order_id, :ordered_date, :status);
        """
    )
    conn.execute(
        order_query,
        {
            "order_id":str(data.order_id),
            "ordered_date":datetime.date.today(),
            "status":"PENDING"
        }
    )

def insert_order_items(conn, data:CreateOrderMessage) -> None:
    order_item_query = text(
        """
        INSERT INTO order_items (order_id, product_id, count, price)
        VALUES (:order_id, :product_id, :count, :price);
        """
    )
    conn.execute(
        order_item_query,
        [
            {
                "order_id": str(data.order_id),
                "product_id": str(item.product_id),
                "name": item.product_name,
                "count": int(item.count),
                "price": int(item.amount)
            } for item in data.products
        ]
    )