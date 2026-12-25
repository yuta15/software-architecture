from enum import StrEnum
from datetime import date
from uuid import UUID
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


# Common
class CamelCaseModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True, serialize_by_alias=True)



class MessageOperation(StrEnum):
    ORDER_REQUESTED = "ORDER_REQUESTED"
    ORDER_PAYMENT = "ORDER_PAYMENT"


# ListProduct
class ListProductsMetadata(CamelCaseModel):
    products_count: int


class Product(CamelCaseModel):
    product_id: UUID
    product_name: str
    amount: int


class ListProductsResponse(CamelCaseModel):
    metadata: ListProductsMetadata
    products: list[Product]


# CreateOrder
class OrderItem(CamelCaseModel):
    product_id: UUID
    quantity: int


class CreateOrderRequest(CamelCaseModel):
    items: list[OrderItem]


class CreateOrderResponse(CamelCaseModel):
    order_id: UUID


class MessageOrderItem(CamelCaseModel):
    product_id: UUID
    product_name: str
    amount: int
    quantity: int


class CreateOrderMessage(CamelCaseModel):
    operation: MessageOperation = MessageOperation.ORDER_REQUESTED
    order_id: UUID
    products:list[MessageOrderItem]


# ListOrder
class OrderStatus(StrEnum):
    PENDING = "PENDING"
    AWAITING_PAYMENT = "AWAITING_PAYMENT"
    PROCESSING_PAYMENT = "PROCESSING_PAYMENT"
    PREPARING_SHIPMENT = "PREPARING_SHIPMENT"
    SHIPPED = "SHIPPED"
    ERROR = "ERROR"


class ListOrdersMetadata(CamelCaseModel):
    order_count:int


class Order(CamelCaseModel):
    order_id: UUID
    total: int
    ordered_date: date
    status: OrderStatus


class ListOrdersResponse(CamelCaseModel):
    metadata: ListOrdersMetadata
    orders: list[Order]


# Payment
class PaymentMessage(CamelCaseModel):
    operation: MessageOperation = MessageOperation.ORDER_PAYMENT
    order_id: UUID
    total: int
