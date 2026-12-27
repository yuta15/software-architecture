from datetime import date
from uuid import UUID
from dataclasses import dataclass
from enum import StrEnum


class OrderStatus(StrEnum):
    PENDING = "PENDING"
    AWAITING_PAYMENT = "AWAITING_PAYMENT"
    PROCESSING_PAYMENT = "PROCESSING_PAYMENT"
    PREPARING_SHIPMENT = "PREPARING_SHIPMENT"
    SHIPPED = "SHIPPED"
    ERROR = "ERROR"


@dataclass(frozen=True)
class OrderItem:
    product_id: UUID
    count: int
    price: int


@dataclass(frozen=True)
class Order:
    order_id:UUID
    ordered_date: date
    status: OrderStatus
    products: list[OrderItem]


@dataclass(frozen=True)
class Product:
    product_id:UUID
    product_name: str
    amount: int


@dataclass(frozen=True)
class RequestOrderItem:
    product_id: UUID
    count: int


@dataclass(frozen=True)
class OrderRequest:
    order_id: UUID
    ordered_date: date
    status: OrderStatus
    products: list[RequestOrderItem]