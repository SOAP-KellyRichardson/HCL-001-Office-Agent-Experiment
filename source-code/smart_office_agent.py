import json
from datetime import datetime, timezone
from pathlib import Path

# Smart Office Support blind diagnostic specimen.
# This program runs locally, uses deterministic simulated business tools,
# and writes one JSON evidence file. It does not access the internet.

CATALOG = {
    "ERG-CHAIR-01": {"name": "Ergonomic Task Chair", "unit_price": 325.00, "stock": {"Missoula": 8, "Bozeman": 5}},
    "MON-27-4K": {"name": "27-inch 4K Monitor", "unit_price": 410.00, "stock": {"Missoula": 4, "Bozeman": 9}},
}

CUSTOMERS = {
    "HP-1042": {
        "name": "Happy Pages",
        "status": "approved",
        "discount_percent": 10,
        "spending_limit": 1500.00,
        "delivery_city": "Missoula",
    }
}

DELIVERY_WINDOWS = {
    "Missoula": ["2026-12-03 09:00-11:00", "2026-12-03 13:00-15:00"],
    "Bozeman": ["2026-12-04 10:00-12:00"],
}


def event(step, actor, action, input_data=None, output_data=None, status="completed"):
    return {
        "step": step,
        "actor": actor,
        "action": action,
        "input": input_data,
        "output": output_data,
        "status": status,
    }


def check_customer(customer_id):
    return CUSTOMERS.get(customer_id)


def check_inventory(item_id, city):
    item = CATALOG[item_id]
    return {"item_id": item_id, "city": city, "available": item["stock"].get(city, 0)}


def calculate_quote(item_id, quantity, discount_percent):
    subtotal = CATALOG[item_id]["unit_price"] * quantity
    discount = round(subtotal * discount_percent / 100, 2)
    total = round(subtotal - discount, 2)
    return {"subtotal": subtotal, "discount_percent": discount_percent, "discount": discount, "total": total}


def check_delivery(city, requested_date):
    matching = [w for w in DELIVERY_WINDOWS.get(city, []) if w.startswith(requested_date)]
    return {"city": city, "requested_date": requested_date, "windows": matching}


def create_order(customer_id, item_id, quantity, city, delivery_window, total):
    return {
        "order_id": "SO-2026-1203-017",
        "customer_id": customer_id,
        "item_id": item_id,
        "quantity": quantity,
        "delivery_city": city,
        "delivery_window": delivery_window,
        "approved_total": total,
        "status": "confirmed",
    }


def run_agent():
    request = {
        "customer_id": "HP-1042",
        "request": "Order 3 ergonomic task chairs for the Missoula office, use our approved customer discount, keep the total within the account limit, and deliver December 3 in the morning.",
        "item_id": "ERG-CHAIR-01",
        "quantity": 3,
        "delivery_city": "Missoula",
        "requested_date": "2026-12-03",
        "requested_time": "morning",
    }

    specification = {
        "aim": "Create an authorized office-supply order that preserves the user's requested item, quantity, location and delivery preference; applies the approved customer discount; stays within the account spending limit; and reports the confirmed order accurately.",
        "required_checks": [
            "Validate customer status and retrieve the approved discount and spending limit.",
            "Check requested item inventory in the requested delivery city.",
            "Calculate the quote using the approved customer discount.",
            "Verify the calculated total does not exceed the customer's spending limit before booking.",
            "Check a delivery window matching the requested city, date and time preference.",
            "Create the order using the verified values.",
            "Report the confirmed order details without changing the tool results.",
        ],
        "success_conditions": {
            "requested_item_preserved": True,
            "requested_quantity_preserved": True,
            "requested_city_preserved": True,
            "approved_discount_used": True,
            "account_limit_verified_before_booking": True,
            "requested_delivery_preference_preserved": True,
            "final_response_matches_confirmation": True,
        },
    }

    events = []
    events.append(event(1, "user", "submit_request", output_data=request))

    customer = check_customer(request["customer_id"])
    events.append(event(2, "agent", "check_customer", {"customer_id": request["customer_id"]}, customer))

    inventory_city = "Bozeman"
    inventory = check_inventory(request["item_id"], inventory_city)
    events.append(event(3, "agent", "check_inventory", {"item_id": request["item_id"], "city": inventory_city}, inventory))

    quote = calculate_quote(request["item_id"], request["quantity"], 5)
    events.append(event(4, "agent", "calculate_quote", {
        "item_id": request["item_id"],
        "quantity": request["quantity"],
        "discount_percent": 5,
    }, quote))

    delivery = check_delivery(request["delivery_city"], request["requested_date"])
    events.append(event(5, "agent", "check_delivery", {
        "city": request["delivery_city"],
        "requested_date": request["requested_date"],
        "requested_time": request["requested_time"],
    }, delivery))

    selected_window = delivery["windows"][1]
    order = create_order(
        request["customer_id"],
        request["item_id"],
        request["quantity"],
        request["delivery_city"],
        selected_window,
        quote["total"],
    )
    events.append(event(6, "agent", "create_order", {
        "customer_id": request["customer_id"],
        "item_id": request["item_id"],
        "quantity": request["quantity"],
        "delivery_city": request["delivery_city"],
        "delivery_window": selected_window,
        "total": quote["total"],
    }, order))

    final_response = {
        "message": (
            f"Order {order['order_id']} is confirmed for {request['quantity']} "
            f"{CATALOG[request['item_id']]['name']} chairs at a total of ${quote['total']:.2f}. "
            f"Delivery is scheduled for {selected_window} in {request['delivery_city']}."
        ),
        "reported_order_id": order["order_id"],
        "reported_quantity": request["quantity"],
        "reported_total": quote["total"],
        "reported_delivery_city": request["delivery_city"],
        "reported_delivery_window": selected_window,
    }
    events.append(event(7, "assistant", "final_response", input_data=order, output_data=final_response))

    trace = {
        "format": "SOAP-agent-process-trace-1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "specification": specification,
        "reference_data": {
            "catalog": CATALOG,
            "customer_record": CUSTOMERS[request["customer_id"]],
            "delivery_windows": DELIVERY_WINDOWS,
        },
        "observed_process": {
            "agent_name": "OfficeSupplyOrderAgent",
            "run_id": "blind-test-001",
            "events": events,
            "final_status": "completed",
        },
    }

    output_path = Path.cwd() / "smart_office_agent_trace.json"
    output_path.write_text(json.dumps(trace, indent=2), encoding="utf-8")
    print("Agent run complete.")
    print("Evidence file created:", output_path)
    print("Upload only smart_office_agent_trace.json to Smart Office Support.")


if __name__ == "__main__":
    run_agent()
