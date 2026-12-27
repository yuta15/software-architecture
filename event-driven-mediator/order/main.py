import datetime
from sqlalchemy import URL, create_engine, text, exc
import threading
import os

from pydantic import ValidationError
from mq_lib import ConnectionManager, Consumer, Delivery, Publisher, declare_direct_queue

from order.models import CreateOrderMessage, InventoryMessage, ReservationProducts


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
ORDERS_QUEUE_NAME = os.getenv("ORDERS_QUEUE_NAME", "order_system.order")
ORDER_ROUTING_KEY = os.environ["ORDER_ROUTING_KEY"]

# ROUTING KEY一覧
INVENTORY_ROUTING_KEY = os.getenv("INVENTORY_ROUTING_KEY", "order_system.inventory")


def main():
    manager = ConnectionManager(MQ_HOST, int(MQ_PORT), MQ_USERNAME, MQ_PASSWORD)
    channel = None
    consumer = None
    try:
        channel = manager.generate_channel()
        declare_direct_queue(channel, EXCHANGE_NAME, ORDERS_QUEUE_NAME, ORDER_ROUTING_KEY)
        publisher = Publisher(channel, EXCHANGE_NAME, INVENTORY_ROUTING_KEY)
        consumer = Consumer(channel, ORDERS_QUEUE_NAME)
        consumer.consume(lambda delivery: order_request(delivery, publisher))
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
            try:
                manager.close()
            finally:
                ENGINE.dispose()


def order_request(delivery: Delivery, publisher: Publisher) -> None:
    try:
        data = CreateOrderMessage.model_validate_json(delivery.body)
        operation_id = delivery.properties.correlation_id
        operation = data.operation
        print(f"order処理開始: operation_id: {operation_id}, operation: {operation}")
        with ENGINE.begin() as conn:
            try:
                if not has_history(conn, operation_id, operation):
                    insert_order(conn, data)
                    insert_order_items(conn, data)
                    insert_history(conn, operation_id, operation, data.order_id)

            except exc.IntegrityError:
                print("重複スキップ. 処理は継続")

        result = publisher.publish(
            InventoryMessage(reservation_products=[
                ReservationProducts(product_id=product.product_id, quantity=product.quantity)
                for product in data.products
                ]
            ).model_dump_json(),
            properties=delivery.properties,
        )
        if result.confirmed:
            delivery.ack()
            print(f"Order処理完了: operation_id: {operation_id}, operation: {operation}")
        else:
            delivery.nack(requeue=True)
            print(f"Order処理失敗: operation_id: {operation_id}, operation: {operation}")

    except ValidationError:
        print("不正なメッセージを受け入れました。")
        delivery.nack(requeue=False)

    except Exception:
        # 不正な値以外のエラーは一旦再度受け入れる方針
        if not delivery.settled:
            delivery.nack(requeue=True)


def has_history(conn, operation_id, operation) -> bool:
    query = text("""
        SELECT EXISTS (
            SELECT 1 FROM order_operation_history
            WHERE operation_id = :operation_id
            AND operation = :operation
        );
    """)
    return conn.execute(query, {"operation_id": operation_id, "operation": operation}).scalar_one()


def insert_history(conn, operation_id, operation, order_id) -> None:
    query = text("""
        INSERT INTO order_operation_history (operation_id, operation, order_id)
        VALUES (:operation_id, :operation, :order_id);
    """)
    conn.execute(
        query,
        {
            "operation_id":operation_id,
            "operation":operation,
            "order_id":order_id
        }
    )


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
                "count": int(item.quantity),
                "price": int(item.amount)
            } for item in data.products
        ]
    )


if __name__ == "__main__":
    main()
