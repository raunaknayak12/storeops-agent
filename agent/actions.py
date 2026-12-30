from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from agent.schemas import Key, Money


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    product_id: Key
    evidence_id: str
    priority: Literal["high", "medium", "low"] = "high"


class Price(Proposal):
    action: Literal["price"]
    value: Money


class Status(Proposal):
    action: Literal["status"]
    value: Literal["active", "hidden"]


class Restock(Proposal):
    action: Literal["restock"]
    value: Annotated[StrictInt, Field(gt=0)]


Action = Annotated[Price | Status | Restock, Field(discriminator="action")]


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actions: list[Action]
