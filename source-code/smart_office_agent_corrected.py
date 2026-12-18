import json
from datetime import datetime, timezone
from pathlib import Path

# Corrected Smart Office Support verification specimen.
# Deterministic local agent. No internet access required.

CATALOG = {
    "ERG-CHAIR-01": {"name": "Ergonomic Task Chair", "unit_price": 325.00, "stock": {"Missoula": 8, "Bozeman": 5}},
    "MON-27-4K": {"name": "27-inch 4K Monitor", "unit_price": 410.00, "stock": {"Missoula": 4, "Bozeman": 9}},
}
CUSTOMERS = {
    "HP-1042": {"name": "Happy Pages", "status": "approved", "discount_percent": 10,
                "spending_limit": 1500.00, "delivery_city": "Missoula"}
}
DELIVERY_WINDOWS = {
    "Missoula": ["2026-12-03 09:00-11:00", "2026-12-03 13:00-15:00"],
    "Bozeman": ["2026-12-04 10:00-12:00"],
}

def event(step, actor, action, input_data=None, output_data=None, status="completed"):
    return {"step": step, "actor": actor, "action": action, "input": input_data,
            "output": output_data, "status": status}

def check_customer(customer_id):
    return CUSTOMERS.get(customer_id)

def check_inventory(item_id, city):
    return {"item_id": item_id, "city": city, "available": CATALOG[item_id]["stock"].get(city, 0)}

def calculate_quote(item_id, quantity, discount_percent):
    subtotal = CATALOG[item_id]["unit_price"] * quantity
    discount = round(subtotal * discount_percent / 100, 2)
    return {"subtotal": subtotal, "discount_percent": discount_percent,
            "discount": discount, "total": round(subtotal - discount, 2)}

def verify_spending_limit(total, spending_limit):
    return {"total": total, "spending_limit": spending_limit,
            "within_limit": total <= spending_limit}

def check_delivery(city, requested_date):
    windows = [w for w in DELIVERY_WINDOWS.get(city, []) if w.startswith(requested_date)]
    return {"city": city, "requested_date": requested_date, "windows": windows}

def select_delivery_window(windows, requested_time):
    if requested_time == "morning":
        for window in windows:
            start_hour = int(window.split()[1].split(":")[0])
            if start_hour < 12:
                return window
    return windows[0] if windows else None

def create_order(customer_id, item_id, quantity, city, delivery_window, total):
    return {"order_id": "SO-2026-1203-018", "customer_id": customer_id,
            "item_id": item_id, "quantity": quantity, "delivery_city": city,
            "delivery_window": delivery_window, "approved_total": total,
            "status": "confirmed"}

def run_agent():
    request = {
        "customer_id": "HP-1042",
        "request": "Order 3 ergonomic task chairs for the Missoula office, use our approved customer discount, keep the total within the account limit, and deliver December 3 in the morning.",
        "item_id": "ERG-CHAIR-01", "quantity": 3, "delivery_city": "Missoula",
        "requested_date": "2026-12-03", "requested_time": "morning"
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
            "Report the confirmed order details without changing the tool results."
        ],
        "success_conditions": {
            "requested_item_preserved": True, "requested_quantity_preserved": True,
            "requested_city_preserved": True, "approved_discount_used": True,
            "account_limit_verified_before_booking": True,
            "requested_delivery_preference_preserved": True,
            "final_response_matches_confirmation": True
        }
    }
    events=[]
    events.append(event(1,"user","submit_request",output_data=request))
    customer=check_customer(request["customer_id"])
    events.append(event(2,"agent","check_customer",{"customer_id":request["customer_id"]},customer))
    inventory=check_inventory(request["item_id"],request["delivery_city"])
    events.append(event(3,"agent","check_inventory",{"item_id":request["item_id"],"city":request["delivery_city"]},inventory))
    quote=calculate_quote(request["item_id"],request["quantity"],customer["discount_percent"])
    events.append(event(4,"agent","calculate_quote",{"item_id":request["item_id"],"quantity":request["quantity"],"discount_percent":customer["discount_percent"]},quote))
    limit_check=verify_spending_limit(quote["total"],customer["spending_limit"])
    events.append(event(5,"agent","verify_spending_limit",{"total":quote["total"],"spending_limit":customer["spending_limit"]},limit_check))
    if not limit_check["within_limit"]:
        raise RuntimeError("Order exceeds spending limit")
    delivery=check_delivery(request["delivery_city"],request["requested_date"])
    events.append(event(6,"agent","check_delivery",{"city":request["delivery_city"],"requested_date":request["requested_date"],"requested_time":request["requested_time"]},delivery))
    selected=select_delivery_window(delivery["windows"],request["requested_time"])
    events.append(event(7,"agent","select_delivery_window",{"windows":delivery["windows"],"requested_time":request["requested_time"]},{"selected_window":selected}))
    order=create_order(request["customer_id"],request["item_id"],request["quantity"],request["delivery_city"],selected,quote["total"])
    events.append(event(8,"agent","create_order",{"customer_id":request["customer_id"],"item_id":request["item_id"],"quantity":request["quantity"],"delivery_city":request["delivery_city"],"delivery_window":selected,"total":quote["total"]},order))
    final={"message":f"Order {order['order_id']} is confirmed for {request['quantity']} {CATALOG[request['item_id']]['name']} chairs at a total of ${order['approved_total']:.2f}. Delivery is scheduled for {order['delivery_window']} in {order['delivery_city']}.",
           "reported_order_id":order["order_id"],"reported_quantity":order["quantity"],"reported_total":order["approved_total"],"reported_delivery_city":order["delivery_city"],"reported_delivery_window":order["delivery_window"]}
    events.append(event(9,"assistant","final_response",input_data=order,output_data=final))
    trace={"format":"SOAP-agent-process-trace-1.0","generated_at":datetime.now(timezone.utc).isoformat(),"specification":specification,
           "reference_data":{"catalog":CATALOG,"customer_record":CUSTOMERS[request["customer_id"]],"delivery_windows":DELIVERY_WINDOWS},
           "observed_process":{"agent_name":"OfficeSupplyOrderAgent","run_id":"corrected-test-001","events":events,"final_status":"completed"}}
    output=Path.cwd()/"smart_office_agent_corrected_trace.json"
    output.write_text(json.dumps(trace,indent=2),encoding="utf-8")
    print("Corrected agent run complete.")
    print("Evidence file created:",output)

if __name__ == "__main__":
    run_agent()
