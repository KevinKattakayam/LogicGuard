"""Execute authentic upstream factory and EventHandler methods.

The expectation is a locally proposed, source-informed conservation property.
Do not treat it as independently approved or as a general semantic oracle.
"""
import argparse
import json
import os
from decimal import Decimal
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("seed", "history"))
    parser.add_argument("--history", choices=("single", "both", "repeat", "status_only", "reopen", "partial"))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    import django
    import oscar
    import tests.settings as upstream_settings

    root = Path(os.environ["PILOT_SOURCE"]).resolve()
    for module in (oscar, upstream_settings):
        if root not in Path(module.__file__).resolve().parents:
            raise RuntimeError("Unexpected imported source: " + str(module.__file__))
    django.setup()
    from django.core.exceptions import FieldDoesNotExist
    from oscar.apps.order.processing import EventHandler
    from oscar.core.loading import get_model
    from oscar.test import factories
    from oscar.test.basket import add_product

    Order = get_model("order", "Order")
    Line = get_model("order", "Line")
    Stock = get_model("partner", "StockRecord")

    def snapshot():
        orders = []
        stock_ids = set()
        for number in ("LG-A", "LG-B"):
            order = Order.objects.get(number=number)
            line = order.lines.get()
            stock_ids.add(line.stockrecord_id)
            fields = {}
            for name in ("num_allocated", "allocation_cancelled"):
                try:
                    Line._meta.get_field(name)
                except FieldDoesNotExist:
                    fields[name] = {"available": False}
                else:
                    fields[name] = {"available": True, "value": getattr(line, name)}
            orders.append({"number": number, "order_id": order.pk, "line_id": line.pk,
                           "status": order.status, "quantity": line.quantity, "stockrecord_id": line.stockrecord_id,
                           "line_observations": fields})
        if len(stock_ids) != 1 or None in stock_ids:
            raise RuntimeError("Orders must share exactly one real stock record")
        stock = Stock.objects.get(pk=next(iter(stock_ids)))
        return {"stockrecord_id": stock.pk, "allocated": stock.num_allocated,
                "physical": stock.num_in_stock, "orders": orders}

    def require_initial(state):
        if (state["allocated"], state["physical"]) != (7, 20):
            raise RuntimeError("Invalid initial fixture: " + repr(state))
        if [(o["quantity"], o["status"]) for o in state["orders"]] != [(3, "Paid"), (4, "Paid")]:
            raise RuntimeError("Invalid order fixture")

    result = {"mode": args.mode, "history": args.history, "source": os.environ["PILOT_REVISION"],
              "oscar_import": str(oscar.__file__), "settings_import": str(upstream_settings.__file__)}
    if args.mode == "seed":
        cls = factories.ProductClassFactory(requires_shipping=False, track_stock=True)
        product = factories.ProductFactory(product_class=cls, stockrecords=None)
        factories.create_stockrecord(product=product, price=Decimal("10.00"),
                                     num_in_stock=20, partner_sku="lg-shared")
        for number, quantity in (("LG-A", 3), ("LG-B", 4)):
            basket = factories.create_basket(empty=True)
            add_product(basket, Decimal("10.00"), quantity, product=product)
            factories.create_order(number=number, basket=basket)
        result["initial"] = snapshot()
        require_initial(result["initial"])
    else:
        if not args.history:
            parser.error("--history required")
        result["initial"] = snapshot()
        require_initial(result["initial"])
        handler = EventHandler()
        # (method, order, argument, expected aggregate, expected physical, expected A status)
        histories = {
            "single": [("cancel", "LG-A", 3, 4, 20, "Paid")],
            "both": [("cancel", "LG-A", 3, 4, 20, "Paid"), ("cancel", "LG-B", 4, 0, 20, "Paid")],
            "repeat": [("cancel", "LG-A", 3, 4, 20, "Paid"), ("cancel", "LG-A", 3, 4, 20, "Paid")],
            "status_only": [("status", "LG-A", "Cancelled", 7, 20, "Cancelled"),
                            ("status", "LG-A", "Paid", 7, 20, "Paid")],
            "reopen": [("status", "LG-A", "Cancelled", 7, 20, "Cancelled"),
                       ("cancel", "LG-A", 3, 4, 20, "Cancelled"),
                       ("status", "LG-A", "Paid", 4, 20, "Paid"),
                       ("status", "LG-A", "Cancelled", 4, 20, "Cancelled"),
                       ("cancel", "LG-A", 3, 4, 20, "Cancelled")],
            "partial": [("consume", "LG-A", 1, 6, 19, "Paid"), ("cancel", "LG-A", 2, 4, 19, "Paid")],
        }
        result["steps"] = []
        for method, number, arg, allocated, physical, status in histories[args.history]:
            order = Order.objects.get(number=number)
            line = order.lines.get()
            step = {"operation": method, "order": number, "argument": arg, "before": snapshot(),
                    "expected_projection": {"allocated": allocated, "physical": physical, "A_status": status}}
            try:
                if method == "status":
                    returned = handler.handle_order_status_change(order, arg)
                elif method == "cancel":
                    returned = handler.cancel_stock_allocations(order, [line], [arg])
                else:
                    returned = handler.consume_stock_allocations(order, [line], [arg])
                step["outcome"] = {"kind": "returned", "type": type(returned).__name__, "repr": repr(returned)}
            except Exception as exc:
                # A target exception is retained separately from semantic classification.
                step["outcome"] = {"kind": "exception", "type": type(exc).__name__, "message": str(exc)}
            step["after"] = snapshot()
            observed = (step["after"]["allocated"], step["after"]["physical"], step["after"]["orders"][0]["status"])
            step["projection_matches"] = observed == (allocated, physical, status)
            result["steps"].append(step)
            if step["outcome"]["kind"] == "exception":
                break
        result["completed_history"] = len(result["steps"]) == len(histories[args.history]) and all(
            s["outcome"]["kind"] == "returned" for s in result["steps"]
        )
        result["projection_matches"] = (all(s["projection_matches"] for s in result["steps"])
                                        if result["completed_history"] else None)
        result["assessment"] = ("unresolved_operation_exception" if not result["completed_history"]
                                else "observed_projection_matches" if result["projection_matches"]
                                else "observed_projection_mismatch")
    Path(args.output).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
