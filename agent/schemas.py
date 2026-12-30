from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import Field, StrictInt

from store_api import models

Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]
Count = Annotated[StrictInt, Field(ge=0)]
Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]


class Product(models.Product):
    id: Key
    price: Money
    unit_cost: Money
    stock: Count
    supplier_max_restock: Count | None = None


class Metric(models.DailyMetric):
    product_id: Key
    date: date
    orders: Count
    page_views: Count
    revenue: Money


class Event(models.ChangeEvent):
    id: Key
    product_id: Key
    timestamp: datetime


class Order(models.RestockOrder):
    id: Key
    product_id: Key
    quantity: Count
    unit_cost: Money
    total_cost: Money
