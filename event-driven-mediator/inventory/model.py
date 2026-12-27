from enum import StrEnum
from datetime import date
from uuid import UUID
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel



# Common
class CamelCaseModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True, serialize_by_alias=True)


class ReservationProducts(CamelCaseModel):
    product_id:UUID
    quantity: int


class InventoryMessage(CamelCaseModel):
    operation: str = "INVENTORY_RESERVATION"
    reservation_products: list[ReservationProducts]