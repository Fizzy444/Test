"""Unit and cross-module integration tests for inventory management."""

from decimal import Decimal

from ledger.checkout import CartItem, CheckoutEngine, Coupon
from ledger.inventory import InventoryManager, StockHold


def test_prune_expired_holds_removes_all_expired():
    """Verify expired holds are pruned without RuntimeError."""
    mgr = InventoryManager({"KB-01": 10})
    mgr.add_hold(StockHold(hold_id="H-1", sku="KB-01", quantity=2, is_expired=True))
    mgr.add_hold(StockHold(hold_id="H-2", sku="KB-01", quantity=3, is_expired=False))

    pruned = mgr.prune_expired_holds()
    assert pruned == 1
    assert "H-1" not in mgr.holds
    assert "H-2" in mgr.holds
    assert mgr.available_quantity("KB-01") == 7


def test_average_unit_cost_empty_batch_returns_zero():
    """Verify empty batch returns Decimal('0.00') instead of ZeroDivisionError."""
    mgr = InventoryManager()
    assert mgr.average_unit_cost([]) == Decimal("0.00")


def test_average_unit_cost_non_empty():
    """Verify average unit cost calculation for non-empty batch."""
    mgr = InventoryManager()
    prices = [Decimal("10.00"), Decimal("20.00"), Decimal("30.00")]
    assert mgr.average_unit_cost(prices) == Decimal("20.00")


def test_checkout_and_inventory_cross_file_pipeline():
    """Cross-file test: fails in checkout.py first, then in inventory.py once checkout is fixed."""
    engine = CheckoutEngine(region="US-NY")
    engine.add_item(CartItem(sku="KB-01", name="Keyboard", price=Decimal("100.00"), quantity=1))
    engine.add_coupon(Coupon(code="EXP", discount_type="fixed", value=Decimal("20.00"), is_expired=True))
    engine.add_coupon(Coupon(code="SAVE10", discount_type="percentage", value=Decimal("0.10")))

    receipt = engine.checkout()
    assert receipt.discount_total == Decimal("10.00")
    assert receipt.tax_amount == Decimal("7.20")

    mgr = InventoryManager({"KB-01": 5})
    mgr.add_hold(StockHold(hold_id="H-OLD", sku="KB-01", quantity=1, is_expired=True))
    assert mgr.available_quantity("KB-01") == 5
