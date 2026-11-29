"""Tests for payment gateway vs. internal ledger batch reconciliation."""

from decimal import Decimal

from ledger.reconciliation import GatewayTransaction, LedgerEntry, LedgerReconciler


def test_reconcile_exact_match_on_binary_float_edge_amounts():
    reconciler = LedgerReconciler()
    gateway_txns = [
        GatewayTransaction(txn_id="TX-1", order_id="ORD-1001", amount_cents=1999),
        GatewayTransaction(txn_id="TX-2", order_id="ORD-1002", amount_cents=3585),
        GatewayTransaction(txn_id="TX-3", order_id="ORD-1003", amount_cents=2999),
    ]
    ledger_entries = [
        LedgerEntry(order_id="ORD-1001", total=Decimal("19.99")),
        LedgerEntry(order_id="ORD-1002", total=Decimal("35.85")),
        LedgerEntry(order_id="ORD-1003", total=Decimal("29.99")),
    ]

    report = reconciler.reconcile(gateway_txns, ledger_entries)
    assert report.is_clean is True
    assert report.matched_count == 3
    assert report.mismatched_orders == []


def test_reconcile_detects_genuine_discrepancies_and_missing_records():
    reconciler = LedgerReconciler()
    gateway_txns = [
        GatewayTransaction(txn_id="TX-10", order_id="ORD-2001", amount_cents=5000),
        GatewayTransaction(txn_id="TX-11", order_id="ORD-2002", amount_cents=2400),
        GatewayTransaction(txn_id="TX-12", order_id="ORD-ORPHAN", amount_cents=1200),
    ]
    ledger_entries = [
        LedgerEntry(order_id="ORD-2001", total=Decimal("50.00")),
        LedgerEntry(order_id="ORD-2002", total=Decimal("25.00")),
        LedgerEntry(order_id="ORD-UNSETTLED", total=Decimal("15.00")),
    ]

    report = reconciler.reconcile(gateway_txns, ledger_entries)
    assert report.is_clean is False
    assert report.matched_count == 1
    assert report.mismatched_orders == ["ORD-2002"]
    assert report.missing_in_ledger == ["ORD-ORPHAN"]
    assert report.missing_in_gateway == ["ORD-UNSETTLED"]
