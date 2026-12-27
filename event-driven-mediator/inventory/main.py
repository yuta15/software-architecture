from sqlalchemy import URL, create_engine, text
import threading
import os

from pydantic import ValidationError
from mq_lib import ConnectionManager, Consumer, Delivery, declare_direct_queue

from inventory.model import InventoryMessage, ReservationProducts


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
INVENTORY_QUEUE_NAME = os.environ["INVENTORY_QUEUE_NAME"]
INVENTORY_ROUTING_KEY = os.environ["INVENTORY_ROUTING_KEY"]


def main():
    channel = None
    consumer = None
    manager = ConnectionManager(host=MQ_HOST, port=int(MQ_PORT), username=MQ_USERNAME, password=MQ_PASSWORD)
    try:
        channel = manager.generate_channel()
        declare_direct_queue(channel, EXCHANGE_NAME, INVENTORY_QUEUE_NAME, INVENTORY_ROUTING_KEY)
        consumer = Consumer(channel, INVENTORY_QUEUE_NAME)
        consumer.consume(inventory_reservation)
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


def inventory_reservation(delivery: Delivery) -> None:
    try:
        data = InventoryMessage.model_validate_json(delivery.body)
        operation_id = delivery.properties.correlation_id
        operation = data.operation

        print(f"Inventory処理開始: operation_id: {operation_id}, operation: {operation}")
        with ENGINE.begin() as conn:
            if not has_operation_history(conn, operation_id, operation):
                ensure_products(conn, data.reservation_products)
                insert_history(conn, operation_id, operation)

        delivery.ack()
        print(f"Inventory処理終了: operation_id: {operation_id}, operation: {operation}")

    except ValidationError:
        print("不正なメッセージを受け入れました。")
        delivery.nack(requeue=False)
    except Exception:
        # 不正な値以外のエラーは一旦再度受け入れる方針
        if not delivery.settled:
            delivery.nack(requeue=True)


def has_operation_history(conn, operation_id:str, operation:str) -> bool:
    query = text(
        """
            SELECT EXISTS(
                SELECT 1 FROM inventory_histories
                WHERE operation_id = :operation_id
                AND operation = :operation
            );
        """
    )
    return conn.execute(query, {"operation_id": operation_id, "operation": operation}).scalar_one()


def ensure_products(conn, reservation_products:list[ReservationProducts]) -> None:
    if not reservation_products:
        return
    query = text(
        """
        UPDATE inventories SET stock_count = stock_count - :quantity
        WHERE product_id = :product_id
        AND stock_count >= :quantity;
        """
    )
    result = conn.execute(
        query,
        [
            {
                "quantity": reservation_product.quantity,
                "product_id": str(reservation_product.product_id)
            } for reservation_product in reservation_products
        ]
    )
    if result.rowcount != len(reservation_products):
        raise RuntimeError("在庫が足りないよエラー")


def insert_history(conn, operation_id:str, operation:str) -> None:
    query = text(
        """
        INSERT INTO inventory_histories (operation_id, operation)
        VALUES (:operation_id, :operation)
        """
    )
    conn.execute(
        query,
        {
            "operation_id": operation_id,
            "operation": operation
        }
    )


if __name__ == "__main__":
    main()
