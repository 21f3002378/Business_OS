"""The simulator's own count of money and stock.

It is kept separately from the services: it starts from the scenario's numbers, does its
own arithmetic, and never reads a total from the database. Comparing the two at the end
is what makes the reconciliation a real check (S2-12).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal


def rounded(amount: Decimal) -> int:
    return int(amount.quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass
class Book:
    cash: int = 0
    held: int = 0
    owed: int = 0
    promised: int = 0
    stock: dict[str, Decimal] = field(default_factory=dict)

    def change_stock(self, key: str, quantity: Decimal) -> None:
        self.stock[key] = self.stock.get(key, Decimal(0)) + quantity

    def free_cash(self) -> int:
        """Cash that is neither held for customers nor promised to suppliers."""
        return self.cash - self.held - self.promised

    # --- Sales ---

    def advance(self, amount: int) -> None:
        self.cash += amount
        self.held += amount

    def refund(self, amount: int) -> None:
        self.cash -= amount
        self.held -= amount

    def deliver(self, total: int, advance: int) -> None:
        self.held -= advance
        self.owed += total - advance

    def customer_pays(self, amount: int) -> None:
        self.cash += amount
        self.owed -= amount

    # --- Purchases and costs ---

    def promise(self, amount: int) -> None:
        self.promised += amount

    def pay_supplier(self, amount: int) -> None:
        self.cash -= amount
        self.promised -= amount

    def spend(self, amount: int) -> None:
        self.cash -= amount
