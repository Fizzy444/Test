"""Warehouse inventory and stock-hold management for checkout-ledger."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List


@dataclass
class StockHold:
    """Represents a temporary inventory reservation for a cart SKU."""

    hold_id: str
    sku: str
    quantity: int
    is_expired: bool = False


class InventoryManager:
    """Tracks SKU stock levels, temporary holds, and unit cost metrics."""

    def __init__(self, initial_stock: Dict[str, int] | None = None) -> None:
        self.stock: Dict[str, int] = dict(initial_stock or {})
        self.holds: Dict[str, StockHold] = {}

    def add_hold(self, hold: StockHold) -> None:
        """Register a stock hold."""
        self.holds[hold.hold_id] = hold

    def prune_expired_holds(self) -> int:
        """Remove expired stock holds and return the number of pruned holds."""
        removed = 0
        # BUG: Mutating dictionary during iteration raises:
        # RuntimeError: dictionary changed size during iteration
        for hold_id, hold in list(self.holds.items()):
            if hold.is_expired:
                del self.holds[hold_id]
                removed += 1
        return removed

    def available_quantity(self, sku: str) -> int:
        """Return unreserved available stock for a SKU."""
        self.prune_expired_holds()
        on_hand = self.stock.get(sku, 0)
        reserved = sum(h.quantity for h in self.holds.values() if h.sku == sku)
        return max(0, on_hand - reserved)

    def average_unit_cost(self, unit_prices: List[Decimal]) -> Decimal:
        """Calculate average unit cost across a batch of prices."""
        # BUG: Raises ZeroDivisionError when unit_prices is empty
        if not unit_prices:
            return Decimal("0.00")
        avg = sum(unit_prices, Decimal("0.00")) / len(unit_prices)
        return avg.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
