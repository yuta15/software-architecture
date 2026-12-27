from uuid import uuid4, UUID
from datetime import date

from src.business.models import Product, Order, OrderRequest, OrderStatus, RequestOrderItem
from src.persistence import Persistence


class Business:
    def __init__(self, engine):
        self._persistence = Persistence(engine=engine)

    def list_orders(self) -> list[Order]:
        """
        Order一覧を取得するためのメソッド
        """
        return self._persistence.list_orders()

    def list_products(self) -> list[Product]:
        """
        product一覧を取得する
        """
        return self._persistence.list_products()

    def create_order(self, order_items:list[RequestOrderItem]) -> UUID:
        """
        Order新規作成
        """
        order_id = uuid4()
        request = OrderRequest(
            order_id=order_id,
            ordered_date=date.today(),
            status=OrderStatus.PENDING,
            products=order_items

        )
        self._persistence.create_order(request)
        return order_id