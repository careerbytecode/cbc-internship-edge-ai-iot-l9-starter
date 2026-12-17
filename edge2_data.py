"""Practice fleet of the Edge AI & IoT internship, Level 2 (CareerByteCode). Plain Python 3, nothing to install, offline.
Level 1 built ONE sensor node. Level 2 RUNS A FLEET of 12 nodes in the cold rooms of one business: messages arrive late,
twice and out of order, clocks drift, a node goes offline and its small buffer overflows, a model must fit a tiny chip
(int8), new firmware rolls out in waves, batteries run down, links get weak, and every byte sent over 4G costs money.
Everything is plain Python data, the same shape an MQTT broker and a device registry give you."""
import math
import random

SHOPS = [("Anna Bakery", "Chennai", "bakery", "cream cakes"), ("Kumar Mobiles", "Madurai", "phone shop", "phone batteries"),
         ("Green Leaf Cafe", "Bengaluru", "cafe", "milk"), ("Sri Textiles", "Coimbatore", "clothes shop", "dyed silk"),
         ("Book Nook", "Pune", "book shop", "old books"), ("Fresh Mart", "Hyderabad", "grocery", "vegetables"),
         ("Spark Electricals", "Kochi", "electrical shop", "glue tubes"), ("Glow Salon", "Mumbai", "salon", "hair colour"),
         ("Fit Zone", "Delhi", "gym", "protein drinks"), ("Paws Pet Store", "Jaipur", "pet shop", "pet food"),
         ("Toy Planet", "Lucknow", "toy shop", "rubber toys"), ("Sweet Spot", "Kolkata", "sweet shop", "chocolates"),
         ("Print Hub", "Ahmedabad", "print shop", "printer ink"), ("Cycle World", "Mysuru", "cycle shop", "tyre tubes"),
         ("Herbal Care", "Trichy", "pharmacy", "herbal syrups"), ("Pizza Corner", "Chandigarh", "pizza shop", "pizza dough"),
         ("Shoe Box", "Indore", "shoe shop", "leather shoes"), ("Craft Studio", "Goa", "art shop", "clay paints"),
         ("Tech Fix", "Vizag", "laptop repair", "phone screens"), ("Flower Bay", "Puducherry", "florist", "fresh flowers")]
ROOMS = ["cold room A", "cold room B", "freezer", "store", "counter fridge", "back fridge"]
READS = 48          # one reading every 30 minutes = 48 a day
BUFFER = 16         # a node keeps at most 16 unsent readings while offline (the oldest are dropped)


def shop(s):
    s = max(1, min(20, int(s))); n, c, k, g = SHOPS[s - 1]; r = random.Random(7900 + s)
    return {"set": s, "biz": n, "city": c, "kind": k, "goods": g, "ram_kb": r.choice([32, 64]), "flash_kb": r.choice([256, 512]),
            "max_ms": r.choice([40, 60, 80]), "crash_limit": 0.05, "rs_per_mb": r.choice([8, 10, 12]), "alarm_c": 8.0,
            "offline": r.randint(3, 10), "stuck": r.choice([2, 5, 8, 11]), "drain": r.choice([4, 6, 9, 12]),
            "weak": r.choice([1, 7, 10]), "noisy": r.choice([3, 6, 9]), "bad_fw": s % 3 != 0}


def nodes(s):
    """The 12 nodes: id, room, firmware, clock skew (seconds), last 14 days of battery percent, signal (RSSI dBm)."""
    A = shop(s); r = random.Random(8000 + A["set"]); out = []
    for i in range(1, 13):
        rate = 4.5 if i == A["drain"] else r.uniform(0.4, 0.9); start = r.uniform(70, 95)
        out.append({"id": f"n{i:02d}", "room": ROOMS[(i - 1) % 6], "fw": "1.4.2", "skew_s": r.randint(-90, 90),
                    "battery": [round(start - rate * d + r.uniform(-0.3, 0.3), 1) for d in range(14)],
                    "rssi": r.randint(-97, -92) if i == A["weak"] else r.randint(-75, -55),
                    "base": round(r.uniform(2.5, 5.0), 1), "noise": 1.5 if i == A["noisy"] else round(r.uniform(0.15, 0.3), 2)})
    return out


def true_readings(s):
    """What really happened: {node: [48 temperatures]}. One node has a real warm spell (the door was left open)."""
    A = shop(s); r = random.Random(8100 + A["set"]); out = {}; door = r.choice([i for i in range(1, 13) if i not in (A["noisy"], A["stuck"])])
    at = r.randint(10, 36)
    for n in nodes(s):
        i = int(n["id"][1:]); t = [round(n["base"] + r.gauss(0, n["noise"]), 2) for _ in range(READS)]
        if i == door:
            for j in range(at, at + 4):
                t[j] = round(t[j] + 6.5, 2)
        if i == A["stuck"]:
            t = [t[0]] * READS
        out[n["id"]] = t
    return out


def door_node(s):
    A = shop(s); r = random.Random(8100 + A["set"]); return f"n{r.choice([i for i in range(1, 13) if i not in (A['noisy'], A['stuck'])]):02d}"


def messages(s):
    """What the broker received, in ARRIVAL order: {node, seq, ts, c}. ts = the node's own clock (seconds), which is wrong by
    skew_s. QoS 1 sends some messages twice. The offline node sent its buffer late, and lost what did not fit."""
    A = shop(s); r = random.Random(8200 + A["set"]); T = true_readings(s); out = []
    off_id = f"n{A['offline']:02d}"; off_from = r.randint(8, 20); off_len = 24
    for n in nodes(s):
        for q in range(READS):
            m = {"node": n["id"], "seq": q, "ts": q * 1800 + n["skew_s"], "c": T[n["id"]][q]}
            arrive = q * 1800 + r.uniform(0, 2600)
            if n["id"] == off_id and off_from <= q < off_from + off_len:
                if q < off_from + off_len - BUFFER:
                    continue                                       # dropped: the buffer was full
                arrive = (off_from + off_len) * 1800 + q
            out.append((arrive, m))
            if r.random() < 0.04:
                out.append((arrive + r.uniform(1, 900), dict(m)))  # sent twice (QoS 1)
    out.sort(key=lambda x: x[0])
    return [m for _, m in out]


def offline(s):
    """The broker's log: (node, first seq it missed, how many it missed) while the node had no network."""
    A = shop(s); r = random.Random(8200 + A["set"]); return (f"n{A['offline']:02d}", r.randint(8, 20), 24)


def features(s, part="train"):
    """Windows the tiny on-device model must classify: 6 numbers each and 'alarm' 1 or 0. train = 200, test = 120."""
    A = shop(s); r = random.Random(8300 + A["set"] * 2 + (part == "test")); w = [1.6, -0.8, 1.1, 0.0, -1.3, 0.7]; out = []
    for _ in range(200 if part == "train" else 120):
        x = [round(r.gauss(0, 1), 3) for _ in w]; z = sum(a * b for a, b in zip(w, x)) + r.gauss(0, 0.6)
        out.append({"x": x, "alarm": 1 if z > 0.3 else 0})
    return out


def model(s):
    """The trained float model of the node: 6 weights + a bias (a tiny logistic regression), plus a hidden layer of 64 x 6."""
    A = shop(s); r = random.Random(8400 + A["set"])
    w = [round(v + r.uniform(-0.15, 0.15), 4) for v in [1.6, -0.8, 1.1, 0.0, -1.3, 0.7]]
    return {"w": w, "b": round(-0.3 + r.uniform(-0.05, 0.05), 4), "hidden": [[round(r.gauss(0, 0.5), 4) for _ in range(6)] for _ in range(64)]}


def candidates(s):
    """Models you could put on the chip: accuracy, parameters, RAM (KB) at run time and milliseconds per answer (float32)."""
    A = shop(s); r = random.Random(8500 + A["set"]); out = []
    for name, params, acc in (("rules-only", 0, 0.80), ("logreg-6", 7, 0.86), ("mlp-64", 513, 0.90), ("mlp-256", 2049, 0.925),
                              ("cnn-small", 18000, 0.955), ("cnn-medium", 90000, 0.968)):
        out.append({"name": name, "params": params, "acc": round(acc + r.uniform(-0.004, 0.004), 3),
                    "ram_kb": round(4 + params * 4 / 1024 * 1.5, 1), "ms": round(1 + params / 900 + r.uniform(0, 2), 1)})
    return out


def rollout(s, version):
    """Crash reports while firmware `version` rolls out to the 400 nodes of all branches, in waves of 5, 25 and 100 percent."""
    A = shop(s); r = random.Random(8600 + A["set"] + (version == "1.5.1") * 50)
    rate = 0.09 if (version == "1.5.0" and A["bad_fw"]) else 0.012
    out = []
    for wave, share in ((1, 0.05), (2, 0.25), (3, 1.0)):
        n = int(400 * share) - (int(400 * {1: 0, 2: 0.05, 3: 0.25}[wave]))
        out.append({"wave": wave, "devices": n, "crashes": max(0, round(rate * n) + r.choice([-1, 0, 1]))})
    return out


def payload_bytes():
    """Bytes per message on the wire (JSON + MQTT header): one reading, one hourly summary, one alarm event."""
    return {"reading": 64, "summary": 110, "event": 90}


def ai_summary(s):
    """A fleet summary an AI tool wrote this morning. Some claims are wrong: check every one."""
    return [("nodes_online_all_day", 12), ("readings_lost", 0), ("duplicates", 0), ("fw_150_safe", True), ("weak_links", 1)]
