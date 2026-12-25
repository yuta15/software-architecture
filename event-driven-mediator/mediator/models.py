from enum import StrEnum

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class Operation(StrEnum):
    ORDER_REQUESTED = "ORDER_REQUESTED"
    INVENTORY_RESERVATION = "INVENTORY_RESERVATION"
    ORDER_PAYMENT = "ORDER_PAYMENT"
    PROCESS_SHIPMENT = "PROCESS_SHIPMENT"


class CamelCaseModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        serialize_by_alias=True,
        extra="ignore"
    )


class MessageBody(CamelCaseModel):
    operation: Operation