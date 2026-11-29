"""Payment gateway vs. internal ledger batch reconciliation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List


@dataclass(frozen=True)
class GatewayTransaction:
    """Settlement record reported by an external payment processor (amount in minor units)."""

    txn_id: str
    order_id: str
    amount_cents: int
    currency: str = "USD"


@dataclass(frozen=True)
class LedgerEntry:
    """Internal order ledger record (total in major currency units)."""

    order_id: str
    total: Decimal
    currency: str = "USD"


@dataclass(frozen=True)
class ReconciliationReport:
    """Summary of batch reconciliation between gateway records and internal ledger."""

    matched_count: int
    mismatched_orders: List[str]
    missing_in_ledger: List[str]
    missing_in_gateway: List[str]

    @property
    def is_clean(self) -> bool:
        return (
            not self.mismatched_orders
            and not self.missing_in_ledger
            and not self.missing_in_gateway
        )


class LedgerReconciler:
    """Reconciles external payment gateway settlement batches against internal ledger entries."""

    @staticmethod
    def _to_minor_units(amount: Decimal) -> int:
        return int(float(amount) * 100)

    def reconcile(
        self,
        gateway_txns: List[GatewayTransaction],
        ledger_entries: List[LedgerEntry],
    ) -> ReconciliationReport:
        """Compare gateway transactions against internal ledger entries by order_id."""
        ledger_by_order: Dict[str, LedgerEntry] = {
            entry.order_id: entry for entry in ledger_entries
        }
        gateway_by_order: Dict[str, GatewayTransaction] = {
            txn.order_id: txn for txn in gateway_txns
        }

        matched_count = 0
        mismatched_orders: List[str] = []
        missing_in_ledger: List[str] = []
        missing_in_gateway: List[str] = []

        for order_id, txn in gateway_by_order.items():
            entry = ledger_by_order.get(order_id)
            if entry is None:
                missing_in_ledger.append(order_id)
                continue

            expected_cents = self._to_minor_units(entry.total)
            if txn.amount_cents != expected_cents or txn.currency != entry.currency:
                mismatched_orders.append(order_id)
            else:
                matched_count += 1

        for order_id in ledger_by_order:
            if order_id not in gateway_by_order:
                missing_in_gateway.append(order_id)

        return ReconciliationReport(
            matched_count=matched_count,
            mismatched_orders=sorted(mismatched_orders),
            missing_in_ledger=sorted(missing_in_ledger),
            missing_in_gateway=sorted(missing_in_gateway),
        )
