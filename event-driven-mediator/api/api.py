from uuid import UUID
from fastapi import APIRouter, Request, HTTPException
from uuid import uuid4

from sqlalchemy import text, bindparam
from pika import BasicProperties
from mq_lib import Publisher

import api.models as models


router = APIRouter()


def publish_or_unavailable(
    publisher: Publisher, body: str, properties: BasicProperties,
) -> None:
    result = publisher.publish(body, properties=properties)
    if not result.confirmed:
        raise HTTPException(
            status_code=503,
            detail=f"message publish {result.status.value}",
        )


@router.get("/products")
def list_products(request:Request) -> models.ListProductsResponse:
    query = """
        SELECT 
            id AS product_id,
            name AS product_name,
            amount
        FROM products;
    """
    try:
        with request.app.state.engine.connect() as conn:
            result = conn.execute(text(query))
            rows = result.mappings().all()
        return models.ListProductsResponse(
            metadata=models.ListProductsMetadata(products_count=len(rows)),
            products=rows
        )
    except Exception:
        raise HTTPException(status_code=500, detail="internal server error")


@router.post("/orders", status_code=202)
def create_order(request:Request, body:models.CreateOrderRequest) -> models.CreateOrderResponse:
    items = {str(item.product_id):item for item in body.items}
    query = text("""
        SELECT
            id AS product_id,
            name AS product_name,
            amount
        FROM products
        WHERE id IN :product_ids;
    """).bindparams(bindparam("product_ids", expanding=True))
    
    try:
        with request.app.state.engine.connect() as conn:
            result = conn.execute(query, {"product_ids": list(items.keys())})
            rows = result.mappings().all()

        message_items = []

        for row in rows:
            message_items.append(models.MessageOrderItem(
                product_id=row["product_id"],
                product_name=row["product_name"],
                amount=row["amount"],
                quantity=items[row["product_id"]].quantity
            ))

        """
        TODO:   operation_idを生成して渡すようにする。
                オペレーション全体で処理全体を判別するためのIDを作成しpropertiesに設定して送信する。
                これにより、各WORKERに対してoperation_idを共有する。
        """
        order_id = uuid4()
        operation_id = uuid4()
        publish_or_unavailable(
            request.app.state.publisher,
            models.CreateOrderMessage(order_id=order_id, products=message_items).model_dump_json(),
            BasicProperties(
                correlation_id=str(operation_id),
                content_type="application/json",
            ),
        )

        return models.CreateOrderResponse(order_id=order_id)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="internal server error")


@router.get("/orders")
def list_orders(request:Request) -> models.ListOrdersResponse:
    query = text("""
        SELECT
            o.id AS order_id,
            o.ordered_date,
            o.status,
            SUM(oi.price * oi.count) as total
        FROM orders AS o
        JOIN order_items AS oi ON o.id = oi.order_id
        GROUP BY o.id, o.ordered_date, o.status;
    """)
    try: 
        with request.app.state.engine.connect() as conn:
            result = conn.execute(query)
            rows = result.mappings().all()
        
        return models.ListOrdersResponse(
            metadata=models.ListOrdersMetadata(order_count=len(rows)),
            orders=rows
        )

    except Exception:
        raise HTTPException(status_code=500, detail="Internal Server Error")


@router.post("/orders/{order_id}/payment", status_code=202)
def payment(request:Request, order_id:UUID) -> None:
    query = text("""
        SELECT
            o.id AS order_id,
            SUM(oi.price * oi.count) as total
        FROM orders AS o
        JOIN order_items AS oi ON o.id = oi.order_id
        WHERE o.id = :order_id
        GROUP BY o.id;
    """)
    try: 
        with request.app.state.engine.connect() as conn:
            result = conn.execute(query, {"order_id": str(order_id)})
            row = result.mappings().one_or_none()

        if row is None:
            raise HTTPException(status_code=404, detail="specified order is not found")
        operation_id = uuid4()
        publish_or_unavailable(
            request.app.state.publisher,
            models.PaymentMessage(**row).model_dump_json(),
            BasicProperties(
                correlation_id=str(operation_id),
                content_type="application/json",
            ),
        )
        return
    except HTTPException as e:
        raise

    except Exception:
        raise HTTPException(status_code=500, detail="Internal Server Error")
