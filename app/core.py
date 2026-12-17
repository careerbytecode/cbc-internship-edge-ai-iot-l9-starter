"""The core of the node health check: the fleet rules of your Level 2 work in plain Python. A node is judged on its battery
drain, signal, and whether its sensor is stuck (no change at all) or noisy; a warm reading is a real alarm. No web code."""
import edge2_data as DD

from app.my_set import SET   # Day 1 writes app/my_set.py with your set number;      # your set number: the fleet sample() uses
TITLE = "Node health check"
A = DD.shop(SET)
FIELDS = {"node": {"type": "choice", "choices": [f"n{i:02d}" for i in range(1, 13)]}, "battery_pct": {"type": "float", "min": 0.0, "max": 100.0},
          "drop_per_day": {"type": "float", "min": 0.0, "max": 100.0}, "rssi": {"type": "int", "min": -130, "max": 0},
          "temp_c": {"type": "float", "min": -40.0, "max": 60.0}, "temp_jitter": {"type": "float", "min": 0.0, "max": 50.0}}


def predict(x):
    """x = one node's numbers. Returns label (ok / fix the node / alarm), score (0-100) and every reason."""
    fix = []
    if x["drop_per_day"] >= 3:
        days = int(x["battery_pct"] / x["drop_per_day"])
        fix.append(f"battery drains {x['drop_per_day']}% a day: empty in about {days} days")
    if x["rssi"] <= -90:
        fix.append(f"weak signal ({x['rssi']} dBm): move the gateway or add an antenna")
    if x["temp_jitter"] == 0:
        fix.append("the sensor is stuck: the same value every time")
    elif x["temp_jitter"] >= 0.8:
        fix.append(f"noisy sensor (jumps {x['temp_jitter']} C between readings): check its wire")
    if x["temp_c"] >= A["alarm_c"] and x["temp_jitter"] > 0:
        return {"label": "alarm", "score": 100, "why": [f"{x['temp_c']} C is at or over {A['alarm_c']} C: check the door now"] + fix}
    return {"label": "fix the node" if fix else "ok", "score": min(100, 30 * len(fix)), "why": fix or ["battery, signal and sensor look fine"]}


def from_fleet(s, node_no):
    """The real numbers of one node of set s: battery now, drain per day, signal, last reading and the jitter: the middle
    (median) jump between two readings of the day. A short warm spell (door open) barely moves the median; a noisy wire does."""
    n = DD.nodes(s)[node_no - 1]; t = DD.true_readings(s)[n["id"]]
    jumps = sorted(abs(a - b) for a, b in zip(t, t[1:])); spread = round((jumps[len(jumps) // 2 - 1] + jumps[len(jumps) // 2]) / 2, 2)
    return {"node": n["id"], "battery_pct": n["battery"][-1], "drop_per_day": round((n["battery"][0] - n["battery"][-1]) / 13, 2),
            "rssi": n["rssi"], "temp_c": t[-1], "temp_jitter": spread}


def sample(s, k):
    return from_fleet(s, 1 + (5 * k) % 12)


CASES = [   # 8 nodes a senior technician checked
    ({"node": "n01", "battery_pct": 80.0, "drop_per_day": 0.6, "rssi": -65, "temp_c": 3.5, "temp_jitter": 0.2}, "ok"),
    ({"node": "n02", "battery_pct": 72.5, "drop_per_day": 0.8, "rssi": -58, "temp_c": 4.1, "temp_jitter": 0.25}, "ok"),
    ({"node": "n03", "battery_pct": 90.0, "drop_per_day": 0.5, "rssi": -70, "temp_c": 2.9, "temp_jitter": 0.15}, "ok"),
    ({"node": "n04", "battery_pct": 30.0, "drop_per_day": 4.5, "rssi": -60, "temp_c": 3.0, "temp_jitter": 0.2}, "fix the node"),
    ({"node": "n05", "battery_pct": 85.0, "drop_per_day": 0.7, "rssi": -95, "temp_c": 3.2, "temp_jitter": 0.2}, "fix the node"),
    ({"node": "n06", "battery_pct": 85.0, "drop_per_day": 0.7, "rssi": -62, "temp_c": 3.8, "temp_jitter": 0.0}, "fix the node"),
    ({"node": "n07", "battery_pct": 85.0, "drop_per_day": 0.7, "rssi": -62, "temp_c": 9.6, "temp_jitter": 2.4}, "alarm"),
    ({"node": "n08", "battery_pct": 60.0, "drop_per_day": 0.9, "rssi": -66, "temp_c": 10.2, "temp_jitter": 0.3}, "alarm"),
]
