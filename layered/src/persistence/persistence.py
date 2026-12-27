from uuid import UUID
from datetime import date

from sqlalchemy import Engine, text

from src.business.models import OrderItem, Product, OrderStatus, OrderRequest, Order


class Persistence:
    def __init__(self, engine:Engine):
        self._engine = engine

    def list_orders(self) -> list[Order]:
        """
        Order一覧を返却するメソッド
        """
        query = text(
            """
            SELECT
                o.id AS order_id,
                o.ordered_date,
                o.status,
                oi.product_id,
                oi.count,
                oi.price
            FROM orders AS o
            JOIN order_items AS oi ON o.id = oi.order_id
            """
        )
        with self._engine.begin() as conn:
            result = conn.execute(query)
            rows = result.mappings().all()

        orders = {}
        for row in rows:
            order_id = row["order_id"]
            order_item = OrderItem(
                product_id=row["product_id"],
                count=row["count"],
                price=row["price"]
            )
            if order_id in orders:
                orders[order_id]["products"].append(order_item)
            else:
                orders[order_id] = {
                    "order_id": UUID(order_id),
                    "ordered_date": row["ordered_date"],
                    "status": OrderStatus(row["status"]),
                    "products": [order_item]
                    }
        print([Order(**order) for order in orders.values()])
        return [Order(**order) for order in orders.values()]

    def list_products(self) -> list[Product]:
        """
        Order一覧を返却するメソッド
        """
        query = text(
            """
            SELECT id AS product_id, name AS product_name, amount FROM products
            """
        )
        with self._engine.begin() as conn:
            results = conn.execute(query)
            rows = results.mappings().all()
        products = []
        for row in rows:
            products.append(Product(
                product_id=row["product_id"],
                product_name=row["product_name"],
                amount=row["amount"])
            )
        return products

    def create_order(self, order_request:OrderRequest) -> None:
        """
        Orderを作成するメソッド
        """
        order_query = text(
            """
            INSERT INTO orders (id, ordered_date, status)
            VALUES (:id, :ordered_date, :status)
            """
        )
        order_item_query = text(
            """
            INSERT INTO order_items (order_id, product_id, count, price)
            SELECT
                :order_id,
                id,
                :count,
                amount AS price
            FROM products
            WHERE id = :product_id;
            """
        )
        with self._engine.begin() as conn:
            conn.execute(order_query, {
                "id": str(order_request.order_id),
                "ordered_date": str(order_request.ordered_date),
                "status": order_request.status.value
            })
            conn.execute(order_item_query, [
                    {
                        "order_id": str(order_request.order_id),
                        "count": product.count,
                        "product_id": str(product.product_id),
                    } for product in order_request.products
                ]
            )

