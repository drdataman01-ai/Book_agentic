"""Step 1: group related alerts into one incident, suppress flapping, page once.

Alerts belong to the same incident when they fire within 15 minutes of the
group's latest alert and their services are the same or depend on each
other. An alert that fires three or more times within ten minutes is
flapping: it joins its group but never pages again.
"""
from datetime import datetime, timedelta

DEPENDS_ON = {"lockers-api": {"cache", "edge-dns", "auth-api"},
              "courier-api": {"auth-api", "lockers-api"},
              "payments-api": set(), "notifications-worker": set(),
              "partner-gateway": {"lockers-api"}, "auth-api": set(), "cache": set(),
              "edge-dns": set(), "build-server": set()}
P1_ALERTS = {"region europe-west1 availability", "partner order intake at zero",
             "locker open failures"}
CORE = {"lockers-api"}          # 5xx on the locker platform itself is platform-wide impact


def related(a: str, b: str) -> bool:
    return a == b or b in DEPENDS_ON.get(a, set()) or a in DEPENDS_ON.get(b, set())


def _t(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")


def correlate(alerts: list[dict]) -> list[dict]:
    groups = []
    for a in (x for x in alerts if x["state"] == "firing"):
        t = _t(a["t"])
        for g in groups:
            if t - g["_last"] <= timedelta(minutes=15) and any(related(a["service"], s) for s in g["services"]):
                g["alerts"].append(a)
                g["services"].add(a["service"])
                g["_last"] = t
                break
        else:
            groups.append({"_last": t, "alerts": [a], "services": {a["service"]}})
    incidents = []
    for i, g in enumerate(groups, 1):
        fired = {}
        for a in g["alerts"]:
            fired.setdefault((a["service"], a["name"]), []).append(_t(a["t"]))
        flapping = [k for k, ts in fired.items() if len(ts) >= 3 and ts[-1] - ts[0] <= timedelta(minutes=10)]
        names = {a["name"] for a in g["alerts"]}
        incidents.append({
            "incident_id": f"G-{i:03d}", "created": g["alerts"][0]["t"],
            "services": sorted(g["services"]), "alerts": [a["id"] for a in g["alerts"]],
            "alert_names": sorted(names), "flapping": [f"{s}: {n}" for s, n in flapping],
            "noise": all(a.get("noise") for a in g["alerts"]),
            "priority": "P1" if (names & P1_ALERTS or any(a["service"] in CORE and "5xx" in a["name"]
                                                          for a in g["alerts"])) else "P2"})
    return incidents
