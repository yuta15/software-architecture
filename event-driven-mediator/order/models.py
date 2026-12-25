from enum import StrEnum
from uuid import UUID
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelCaseModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True, serialize_by_alias=True)


class MessageOrderItem(CamelCaseModel):
    product_id: UUID
    product_name: str
    amount: int
    quantity: int


class CreateOrderMessage(CamelCaseModel):
    operation: str = "ORDER_REQUESTED"
    order_id: UUID
    products:list[MessageOrderItem]


class ReservationProducts(CamelCaseModel):
    product_id:UUID
    quantity: int


class InventoryMessage(CamelCaseModel):
    operation: str = "INVENTORY_RESERVATION"
    reservation_products: list[ReservationProducts]