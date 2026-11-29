"""Marketplace payment settlement, split-payout allocation, and refund eligibility."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Union


@dataclass(frozen=True)
class PayoutSplit:
    """Represents a recipient's share of a settled payout in basis points (10000 = 100%)."""

    recipient_id: str
    basis_points: int

    def __post_init__(self) -> None:
        if self.basis_points < 0 or self.basis_points > 10000:
            raise ValueError(f"Invalid basis_points {self.basis_points} for '{self.recipient_id}'")


@dataclass(frozen=True)
class SettlementSummary:
    """Immutable summary of a fee-adjusted multi-recipient payout allocation."""

    gross_amount: Decimal
    platform_fee: Decimal
    net_amount: Decimal
    allocations: Dict[str, Decimal]


class SettlementAllocator:
    """Handles marketplace fee deduction, split payouts, and refund window checks."""

    @staticmethod
    def _parse_timestamp(ts: Union[datetime, str]) -> datetime:
        if isinstance(ts, datetime):
            if ts.tzinfo is None:
                return ts.replace(tzinfo=timezone.utc)
            return ts
        normalized = ts.strip()
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt

    def allocate_payout(
        self,
        gross_amount: Decimal,
        platform_fee_rate: Decimal,
        splits: List[PayoutSplit],
    ) -> SettlementSummary:
        """Deduct platform fee and distribute net_amount across split recipients."""
        if gross_amount < Decimal("0.00"):
            raise ValueError("gross_amount cannot be negative")
        if platform_fee_rate < Decimal("0.00") or platform_fee_rate > Decimal("1.00"):
            raise ValueError("platform_fee_rate must be between 0.00 and 1.00")
        if not splits:
            raise ValueError("At least one payout split is required")

        total_bps = sum(s.basis_points for s in splits)
        if total_bps != 10000:
            raise ValueError(f"Split basis points must sum to 10000, got {total_bps}")

        platform_fee = (gross_amount * platform_fee_rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        net_amount = (gross_amount - platform_fee).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        allocations: Dict[str, Decimal] = {}
        allocated_sum = Decimal("0.00")
        for split in splits:
            share = (net_amount * Decimal(split.basis_points) / Decimal(10000)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            allocations[split.recipient_id] = (
                allocations.get(split.recipient_id, Decimal("0.00")) + share
            )
            allocated_sum += share

        if allocations and allocated_sum != net_amount:
            diff = net_amount - allocated_sum
            last_recipient = splits[-1].recipient_id
            allocations[last_recipient] += diff

        return SettlementSummary(
            gross_amount=gross_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            platform_fee=platform_fee,
            net_amount=net_amount,
            allocations=allocations,
        )

    def is_refund_eligible(
        self,
        settled_at: Union[datetime, str],
        requested_at: Union[datetime, str],
        window_days: int = 30,
    ) -> bool:
        """Return True if requested_at falls within [settled_at, settled_at + window_days]."""
        if window_days < 0:
            raise ValueError("window_days must be non-negative")

        settled_dt = self._parse_timestamp(settled_at)
        requested_dt = self._parse_timestamp(requested_at)

        if requested_dt < settled_dt:
            return False
        return (requested_dt - settled_dt) <= timedelta(days=window_days)
