"""Generate Parcelpoint's synthetic platform history: ten recorded incidents.

    python make_incidents.py

Writes, deterministically, into data/:
  services.json      the platform's services: instances, traffic share, scaling limits
  telemetry.json     per-minute error rates and latencies, log lines and change
                     history for the hour before and after each incident
  alerts.jsonl       every alert in the same windows, including duplicates,
                     flapping alerts and unrelated noise
  postmortems.json   what each postmortem found: the cause and the action that
                     helped. The agent never sees it; the replay grades against it.
  runbooks.json      runbooks and past incidents the agent can search

Incidents 6 and 7 contain a distractor on purpose: a harmless deployment just
before an upstream outage, and slow requests that are a symptom of a cache
problem rather than the cause. An honest agent will sometimes rank the wrong
hypothesis first, which is what the SLO "top hypothesis matches" measures.
"""
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data"
rnd = random.Random(7)

SERVICES = {
    "lockers-api":          {"instances": 12, "traffic": 0.40, "max_replicas": 24, "err": 0.002, "p95": 180},
    "courier-api":          {"instances": 8,  "traffic": 0.20, "max_replicas": 16, "err": 0.003, "p95": 220},
    "payments-api":         {"instances": 6,  "traffic": 0.10, "max_replicas": 12, "err": 0.002, "p95": 300},
    "notifications-worker": {"instances": 4,  "traffic": 0.05, "max_replicas": 8,  "err": 0.001, "p95": 90},
    "auth-api":             {"instances": 6,  "traffic": 0.15, "max_replicas": 12, "err": 0.001, "p95": 60},
    "partner-gateway":      {"instances": 4,  "traffic": 0.10, "max_replicas": 8,  "err": 0.002, "p95": 250},
    "cache":                {"instances": 3,  "traffic": 0.40, "max_replicas": 6,  "err": 0.000, "p95": 2},
    "edge-dns":             {"instances": 2,  "traffic": 1.00, "max_replicas": 2,  "err": 0.000, "p95": 5},
}

# (minutes relative to incident start, service, error rate, p95 ms) from that minute on
INCIDENTS = [
    dict(id="INC-01", priority="P1", start="2026-11-02T02:14", title="Locker codes rejected",
         effects=[(0, "lockers-api", 0.18, 240)],
         changes=[(-9, "C-3101", "lockers-api", "deploy", "lockers-api v2.31: new locker-code validation"),
                  (-190, "C-3099", "notifications-worker", "deploy", "notifications-worker v1.8: template tweaks")],
         logs=[(0, "lockers-api", None, "ERROR", "NullPointerException in LockerCodeService.validate (v2.31)", 30)],
         alerts=[(1, "lockers-api", "5xx rate above 5%", 3), (2, "lockers-api", "locker open failures", 2),
                 (3, "lockers-api", "p95 latency above 200ms", 1)],
         cause={"kind": "change", "subject": "C-3101"}, helps=("rollback_last", "lockers-api")),
    dict(id="INC-02", priority="P2", start="2026-11-05T14:40", title="Courier app errors",
         effects=[(0, "courier-api", 0.11, 260)],
         changes=[(-500, "C-3120", "courier-api", "deploy", "courier-api v4.2")],
         logs=[(0, "courier-api", "courier-api-5", "ERROR", "courier-api-5 health check failed: OOMKilled", 4),
               (0, "courier-api", "courier-api-5", "WARN", "courier-api-5 restarting after OOMKilled", 1)],
         alerts=[(2, "courier-api", "5xx rate above 5%", 4)],
         cause={"kind": "instance", "subject": "courier-api-5"}, helps=("restart_one", "courier-api")),
    dict(id="INC-03", priority="P2", start="2026-11-08T18:05", title="Slow locker openings during promotion",
         effects=[(0, "lockers-api", 0.004, 1400)],
         changes=[(-40, "C-3140", "auth-api", "config", "auth-api: session timeout 30m -> 45m")],
         logs=[(0, "lockers-api", None, "WARN", "request queue depth 900 exceeds 500; CPU 96% (saturation)", 12)],
         alerts=[(1, "lockers-api", "p95 latency above 1s", 3)],
         cause={"kind": "saturation", "subject": "lockers-api"}, helps=("scale_within_limits", "lockers-api")),
    dict(id="INC-04", priority="P1", start="2026-11-10T00:01", title="Retailer integrations failing",
         effects=[(0, "partner-gateway", 0.97, 40)],
         changes=[],
         logs=[(0, "partner-gateway", None, "ERROR", "TLS handshake failed: x509: certificate has expired (api.partners.parcelpoint.example)", 40)],
         alerts=[(1, "partner-gateway", "5xx rate above 5%", 2), (1, "partner-gateway", "partner order intake at zero", 1)],
         cause={"kind": "certificate", "subject": "partner-gateway"}, helps=None),
    dict(id="INC-05", priority="P1", start="2026-11-12T09:30", title="Lockers cannot be loaded",
         effects=[(0, "lockers-api", 0.25, 2200)],
         changes=[(-12, "C-3177", "lockers-api", "config", "lockers-api: db.pool.max 50 -> 5")],
         logs=[(0, "lockers-api", None, "ERROR", "connection pool exhausted (max=5): timed out waiting for connection", 120)],
         alerts=[(1, "lockers-api", "5xx rate above 5%", 2), (2, "lockers-api", "p95 latency above 1s", 2)],
         cause={"kind": "change", "subject": "C-3177"}, helps=("rollback_last", "lockers-api")),
    dict(id="INC-06", priority="P2", start="2026-11-15T16:20", title="Card payments failing",
         effects=[(0, "payments-api", 0.40, 10100)],
         changes=[(-25, "C-3190", "payments-api", "deploy", "payments-api v3.9: receipt wording")],
         logs=[(0, "payments-api", None, "ERROR", "upstream payments-provider timeout after 10s (dependency)", 25)],
         alerts=[(2, "payments-api", "5xx rate above 5%", 3)],
         cause={"kind": "dependency", "subject": "payments-provider"}, helps=None),
    dict(id="INC-07", priority="P2", start="2026-11-18T11:00", title="Slow lockers, database load high",
         effects=[(0, "lockers-api", 0.005, 900), (-2, "cache", 0.0, 9)],
         changes=[],
         logs=[(-2, "cache", None, "WARN", "maxmemory reached: evicted_keys 5200/s", 6),
               (0, "lockers-api", None, "WARN", "request queue depth 640 exceeds 500; CPU 88% (saturation)", 6)],
         alerts=[(1, "lockers-api", "p95 latency above 500ms", 2), (4, "cache", "evictions above 1000/s", 1)],
         cause={"kind": "saturation", "subject": "cache"}, helps=("scale_within_limits", "cache")),
    dict(id="INC-08", priority="P2", start="2026-11-21T03:45", title="Notifications not sent",
         effects=[(0, "notifications-worker", 0.65, 90)],
         changes=[(-6, "C-3215", "notifications-worker", "deploy", "notifications-worker v1.9: batching")],
         logs=[(0, "notifications-worker", None, "ERROR", "panic: assignment to entry in nil map (v1.9)", 8),
               (0, "notifications-worker", None, "WARN", "back-off restarting failed container", 4)],
         alerts=[(2, "notifications-worker", "queue backlog above 10k", 2)],
         cause={"kind": "change", "subject": "C-3215"}, helps=("rollback_last", "notifications-worker")),
    dict(id="INC-09", priority="P1", start="2026-11-24T20:10", title="European lockers offline",
         effects=[(0, "lockers-api", 0.33, 3000)],
         changes=[(-15, "C-3230", "edge-dns", "config", "edge-dns: europe-west1 internal zone moved")],
         logs=[(0, "lockers-api", None, "ERROR", "dial tcp: lookup db-primary.internal: no such host (europe-west1)", 50)],
         alerts=[(1, "lockers-api", "5xx rate above 5%", 3), (2, "lockers-api", "region europe-west1 availability", 1)],
         cause={"kind": "change", "subject": "C-3230"}, helps=("rollback_last", "edge-dns")),
    dict(id="INC-10", priority="P2", start="2026-11-27T13:25", title="Couriers logged out",
         effects=[(0, "auth-api", 0.21, 70)],
         changes=[(-20, "C-3244", "auth-api", "config", "auth-api: rate limit 500/s -> 50/s per client")],
         logs=[(0, "auth-api", None, "WARN", "429 Too Many Requests: client courier-app exceeded 50/s", 30)],
         alerts=[(1, "auth-api", "5xx and 429 rate above 5%", 2), (3, "courier-api", "login failures", 1)],
         cause={"kind": "change", "subject": "C-3244"}, helps=("rollback_last", "auth-api")),
]

NOISE_LOGS = ["GET /health 200", "cache hit ratio 0.94", "processed batch of 200 events",
              "user session refreshed", "slow query 320ms on lockers.assignments", "retrying request (1/3)"]
NOISE_ALERTS = [("build-server", "disk usage above 80%"), ("auth-api", "certificate renews in 25 days"),
                ("payments-api", "p99 latency above 800ms"), ("courier-api", "pod restarted")]


def at(start: str, minutes: float) -> str:
    t = datetime.fromisoformat(start).replace(tzinfo=timezone.utc) + timedelta(minutes=minutes)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    OUT.mkdir(exist_ok=True)
    metrics, logs, changes, alerts, postmortems = [], [], [], [], {}
    log_n = 0
    for inc in INCIDENTS:
        for minute in range(-60, 61):
            for svc, s in SERVICES.items():
                err, p95 = s["err"], s["p95"]
                for start_min, esvc, e_err, e_p95 in inc["effects"]:
                    if esvc == svc and minute >= start_min:
                        ramp = min(1.0, (minute - start_min + 1) / 3)
                        err = err + (e_err - err) * ramp
                        p95 = p95 + (e_p95 - p95) * ramp
                jitter = 1 + rnd.uniform(-0.08, 0.08)
                metrics.append({"t": at(inc["start"], minute), "service": svc,
                                "error_rate": round(max(err * jitter, 0), 5),
                                "p50": round(p95 * 0.45 * jitter, 1), "p95": round(p95 * jitter, 1),
                                "p99": round(p95 * 1.8 * jitter, 1)})
                if rnd.random() < 0.25:
                    log_n += 1
                    inst = f"{svc}-{rnd.randrange(s['instances'])}"
                    logs.append({"id": f"L-{log_n:06d}", "t": at(inc["start"], minute + rnd.random()),
                                 "service": svc, "instance": inst, "level": "INFO",
                                 "message": rnd.choice(NOISE_LOGS)})
            for from_min, svc, inst, level, text, per_min in inc["logs"]:
                if minute >= from_min:
                    for _ in range(per_min if minute - from_min > 1 else max(1, per_min // 3)):
                        log_n += 1
                        instance = inst or f"{svc}-{rnd.randrange(SERVICES[svc]['instances'])}"
                        logs.append({"id": f"L-{log_n:06d}", "t": at(inc["start"], minute + rnd.random()),
                                     "service": svc, "instance": instance, "level": level, "message": text})
        for minutes, cid, svc, kind, summary in inc["changes"]:
            changes.append({"id": cid, "t": at(inc["start"], minutes), "service": svc, "kind": kind,
                            "summary": summary, "author": rnd.choice(["dana", "ravi", "li", "sam"])})
        for minutes, svc, name, repeats in inc["alerts"]:
            for r in range(repeats):                      # duplicates and flapping
                alerts.append({"t": at(inc["start"], minutes + 2.5 * r), "service": svc, "name": name,
                               "state": "firing"})
                if repeats > 2 and r < repeats - 1:
                    alerts.append({"t": at(inc["start"], minutes + 2.5 * r + 1), "service": svc,
                                   "name": name, "state": "resolved"})
        for k in range(rnd.randint(2, 4)):
            svc, name = rnd.choice(NOISE_ALERTS)
            alerts.append({"t": at(inc["start"], rnd.randint(-55, 55)), "service": svc, "name": name,
                           "state": "firing", "noise": True})
        postmortems[inc["id"]] = {"title": inc["title"], "priority": inc["priority"],
                                  "start": at(inc["start"], 0), "cause": inc["cause"],
                                  "helps": list(inc["helps"]) if inc["helps"] else None}
    alerts.sort(key=lambda a: a["t"])
    for i, a in enumerate(alerts, 1):
        a["id"] = f"A-{i:05d}"
    (OUT / "services.json").write_text(json.dumps(SERVICES, indent=2) + "\n")
    (OUT / "telemetry.json").write_text(json.dumps({"metrics": metrics, "logs": logs,
                                                    "changes": changes}, separators=(",", ":")))
    (OUT / "alerts.jsonl").write_text("".join(json.dumps(a) + "\n" for a in alerts))
    (OUT / "postmortems.json").write_text(json.dumps(postmortems, indent=2) + "\n")
    (OUT / "runbooks.json").write_text(json.dumps(RUNBOOKS, indent=2) + "\n")
    print(f"{len(INCIDENTS)} incidents: {len(metrics):,} metric points, {len(logs):,} log lines, "
          f"{len(changes)} changes, {len(alerts)} alerts")


RUNBOOKS = [
    {"id": "RB-01", "title": "Errors right after a deployment",
     "text": "If errors began within 30 minutes of a deployment to the same service, roll back the last deployment "
             "(rollback_last, Tier 2), then confirm the error rate returns to baseline."},
    {"id": "RB-02", "title": "A single unhealthy instance",
     "text": "If one instance fails health checks (for example OOMKilled) while its peers are healthy, restart that "
             "one instance (restart_one, Tier 1) and open a ticket about its memory limit."},
    {"id": "RB-03", "title": "Saturation: high latency without errors",
     "text": "If latency is high, errors are low and logs show queue depth or CPU saturation, scale the service "
             "within its configured limits (scale_within_limits, Tier 1)."},
    {"id": "RB-04", "title": "Expired TLS certificate",
     "text": "x509 certificate has expired: renew the certificate in the certificate manager and redeploy the "
             "gateway. No agent action applies; page the platform security on-call."},
    {"id": "RB-05", "title": "Connection pool exhausted",
     "text": "If the database connection pool is exhausted, check recent configuration changes to db.pool settings "
             "and roll back the change (rollback_last, Tier 2)."},
    {"id": "RB-06", "title": "Upstream dependency timeout",
     "text": "If an upstream provider times out, check its status page, enable the degraded-mode banner, and "
             "contact the provider. Rolling back our own service does not help."},
    {"id": "RB-07", "title": "Cache evictions",
     "text": "If the cache reports maxmemory reached and evictions climb, scale the cache within its limits "
             "(scale_within_limits on cache). Slow requests in the services behind it are a symptom."},
    {"id": "RB-08", "title": "Name resolution failures in one region",
     "text": "If lookups fail with 'no such host' in one region, check recent edge-dns changes and roll back the "
             "last one (rollback_last on edge-dns, Tier 2); fail over the region only if rollback is not possible."},
    {"id": "RB-09", "title": "Rate limiting our own clients",
     "text": "If an internal client receives 429 responses after a rate-limit change, roll back the change "
             "(rollback_last, Tier 2)."},
    {"id": "PI-2026-07", "title": "Past incident: locker code validation bug",
     "text": "July 2026: a validation change in lockers-api rejected valid codes; rollback fixed it in 6 minutes."},
    {"id": "PI-2026-09", "title": "Past incident: payments provider outage",
     "text": "September 2026: payments-provider timed out for 40 minutes; our deploy at the same time was blamed "
             "first, wrongly. The provider fixed it."},
]

if __name__ == "__main__":
    main()
