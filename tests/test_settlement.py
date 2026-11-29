"""Tests for marketplace settlement allocation and refund eligibility."""

from datetime import datetime, timezone
from decimal import Decimal

from ledger.settlement import PayoutSplit, SettlementAllocator


def test_allocate_payout_preserves_net_total_without_penny_drift():
    allocator = SettlementAllocator()
    splits = [
        PayoutSplit(recipient_id="merchant_a", basis_points=3333),
        PayoutSplit(recipient_id="merchant_b", basis_points=3333),
        PayoutSplit(recipient_id="tax_escrow", basis_points=3334),
    ]
    summary = allocator.allocate_payout(
        gross_amount=Decimal("10.00"),
        platform_fee_rate=Decimal("0.00"),
        splits=splits,
    )
    assert summary.net_amount == Decimal("10.00")
    assert sum(summary.allocations.values()) == summary.net_amount


def test_allocate_payout_with_fee_and_uneven_split():
    allocator = SettlementAllocator()
    splits = [
        PayoutSplit(recipient_id="seller", basis_points=7000),
        PayoutSplit(recipient_id="affiliate", basis_points=1500),
        PayoutSplit(recipient_id="reserve", basis_points=1500),
    ]
    summary = allocator.allocate_payout(
        gross_amount=Decimal("19.99"),
        platform_fee_rate=Decimal("0.029"),
        splits=splits,
    )
    assert summary.platform_fee == Decimal("0.58")
    assert summary.net_amount == Decimal("19.41")
    assert sum(summary.allocations.values()) == Decimal("19.41")


def test_refund_eligible_mixed_naive_and_utc_timestamps():
    allocator = SettlementAllocator()
    settled_iso = "2026-11-01T12:00:00Z"
    requested_naive = datetime(2026, 11, 15, 12, 0, 0)
    assert allocator.is_refund_eligible(settled_iso, requested_naive, window_days=30) is True


def test_refund_ineligible_after_window_expires():
    allocator = SettlementAllocator()
    settled_dt = datetime(2026, 10, 1, 9, 0, 0, tzinfo=timezone.utc)
    requested_dt = datetime(2026, 11, 5, 9, 0, 1)
    assert allocator.is_refund_eligible(settled_dt, requested_dt, window_days=30) is False
