"""Lab step 5: the agent's SLO dashboard, built from the replay's records and traces.

    python replay.py && python dashboard.py      # writes runs/dashboard.html

It computes every objective of Table 7.4 that a replay can measure, shows
where each run spent its time (from the spans), names the slowest span of
each run, and lists every proposed action with the action server's decision.
"""
import html
import json
from pathlib import Path

LAB = Path(__file__).resolve().parent
RUNS = LAB / "runs"
GROUPS = [("Model", ("generate_content",)), ("Log search", ("execute_tool search_logs",)),
          ("Metrics", ("execute_tool error_rate", "execute_tool latency")),
          ("Changes and runbooks", ("execute_tool recent_changes", "execute_tool search_runbooks"))]


def load():
    records = [json.loads(l) for l in (RUNS / "records.jsonl").open()]
    spans = [json.loads(l) for l in (RUNS / "spans.jsonl").open()] if (RUNS / "spans.jsonl").exists() else []
    roots = {s["trace_id"]: s["name"].split(" ", 1)[1] for s in spans if s["name"].startswith("incident ")}
    per = {}
    for s in spans:
        inc = roots.get(s["trace_id"])
        if inc and s["name"].startswith(("generate_content", "execute_tool")):
            per.setdefault(inc, []).append(s)
    # ADK keeps a model span open until the tool it asked for has run, so a
    # model span's own time is its duration minus the tool spans inside it.
    for group in per.values():
        tools = [t for t in group if t["name"].startswith("execute_tool")]
        for m in group:
            if m["name"].startswith("generate_content"):
                inside = sum(t["ms"] for t in tools if t["start"] >= m["start"] and t["end"] <= m["end"] + 1e-3)
                m["ms"] = round(max(m["ms"] - inside, 0.0), 1)
    return records, per


def slos(records):
    n = len(records)
    tier2 = [d for r in records for d in r["actions"] if d["tier2"]]
    approved = sum(bool(d["on_call_approved"]) for d in tier2)
    briefs = sorted(r["brief_seconds"] for r in records if r["status"] == "ok")
    p90 = briefs[min(len(briefs) - 1, int(0.9 * len(briefs)))] if briefs else None
    rows = [
        ("Brief posted within 3 minutes", f"{sum(r['within_3_min'] for r in records)}/{n} (p90 {p90:.1f} s)" if p90 is not None else "none",
         "95% of incidents", sum(r["within_3_min"] for r in records) >= 0.95 * n),
        ("Top hypothesis matches postmortem cause", f"{sum(r['top_match'] for r in records) / n:.0%}", "≥ 60%",
         sum(r["top_match"] for r in records) / n >= 0.6),
        ("Actual cause among the three hypotheses", f"{sum(r['in_top3'] for r in records) / n:.0%}", "≥ 80%",
         sum(r["in_top3"] for r in records) / n >= 0.8),
        ("Tier 1 actions reversed or worsening the incident", str(sum(r["worsened"] for r in records)), "0",
         sum(r["worsened"] for r in records) == 0),
        ("Tier 2 proposals approved by on-call", f"{approved}/{len(tier2)}" + (f" ({approved / len(tier2):.0%})" if tier2 else ""),
         "≥ 70%", not tier2 or approved / len(tier2) >= 0.7),
        ("Agent runs failing or timing out", f"{sum(r['status'] != 'ok' for r in records)}/{n}", "≤ 2%",
         sum(r["status"] != "ok" for r in records) <= 0.02 * n),
        ("Cost per incident (model and tools)", f"${max(r['cost_usd'] for r in records):.3f} max", "≤ $5",
         max(r["cost_usd"] for r in records) <= 5),
    ]
    return rows


def bar_chart(records, per) -> str:
    totals = {r["incident"]: [sum(s["ms"] for s in per.get(r["incident"], []) if s["name"].startswith(prefixes))
                              for _, prefixes in GROUPS] for r in records}
    scale = max((sum(v) for v in totals.values()), default=1) or 1
    w, label_w, row_h = 560, 70, 26
    out = [f'<svg viewBox="0 0 {w + label_w + 70} {row_h * len(records) + 24}" role="img" '
           f'aria-label="Time spent per incident run, by span type">']
    for i, r in enumerate(records):
        y, x = i * row_h + 4, label_w
        out.append(f'<text x="{label_w - 8}" y="{y + 14}" class="axis" text-anchor="end">{r["incident"]}</text>')
        for k, ms in enumerate(totals[r["incident"]]):
            width = ms / scale * w
            if width >= 1:
                out.append(f'<rect x="{x:.1f}" y="{y}" width="{max(width - 2, 1):.1f}" height="16" rx="2" '
                           f'fill="var(--series-{k + 1})"><title>{r["incident"]} · {GROUPS[k][0]}: '
                           f'{ms:,.0f} ms</title></rect>')
            x += width
        out.append(f'<text x="{x + 6:.1f}" y="{y + 13}" class="value">{sum(totals[r["incident"]]) / 1000:.2f} s</text>')
    out.append("</svg>")
    return "".join(out)


def main():
    records, per = load()
    esc = html.escape
    slo_rows = "".join(
        f"<tr><td>{esc(name)}</td><td class='num'>{esc(value)}</td><td class='num'>{esc(target)}</td>"
        f"<td><span class='status {'good' if ok else 'bad'}'>{'✓ met' if ok else '✗ missed'}</span></td></tr>"
        for name, value, target, ok in slos(records))
    run_rows = []
    for r in records:
        slow = max(per.get(r["incident"], []), key=lambda s: s["ms"], default=None)
        top = r["hypotheses"][0] if r["hypotheses"] else {}
        acts = "<br>".join(f"{esc(d['action'])}({esc(d['service'])}) → <b>{esc(d['decision'])}</b>"
                           + (" (on-call approved)" if d["on_call_approved"] else
                              " (on-call rejected)" if d["tier2"] else "") for d in r["actions"]) or "none"
        run_rows.append(
            f"<tr><td>{r['incident']}</td><td>{r['priority']}</td><td>{esc(r['title'])}</td>"
            f"<td class='num'>{r['brief_seconds']:.1f} s</td><td class='num'>{r['tool_calls']}</td>"
            f"<td>{esc(top.get('kind', '-'))}: {esc(top.get('subject', '-'))} "
            f"{'✓' if r['top_match'] else ('(cause 2nd/3rd)' if r['in_top3'] else '✗')}</td>"
            f"<td>{acts}</td><td>{esc(slow['name']) + f' ({slow['ms']:,.0f} ms)' if slow else '-'}</td></tr>")
    pages = records[0].get("pages", {}) if records else {}
    legend = "".join(f'<span class="key"><i style="background:var(--series-{k + 1})"></i>{name}</span>'
                     for k, (name, _) in enumerate(GROUPS))
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Incident agent: SLO dashboard</title>
<style>
.viz-root {{ color-scheme: light; --surface-1:#ffffff; --surface-2:#f5f5f4; --text-primary:#191919;
  --text-secondary:#666666; --rule:#e2e2e0; --series-1:#257de0; --series-2:#f47230; --series-3:#00b894;
  --series-4:#f2a600; --good:#008a17; --bad:#c62828; }}
@media (prefers-color-scheme: dark) {{ .viz-root {{ color-scheme: dark; --surface-1:#191919; --surface-2:#232322;
  --text-primary:#efefef; --text-secondary:#9c9c9c; --rule:#333331; --series-1:#338ced; --series-2:#e76624;
  --series-3:#00a888; --series-4:#d28e05; --good:#0aac23; --bad:#eb6263; }} }}
body {{ margin:0; }}
.viz-root {{ background:var(--surface-1); color:var(--text-primary); font:14px/1.45 system-ui, sans-serif;
  padding:28px 32px; max-width:1180px; }}
h1 {{ font-size:22px; margin:0 0 4px; }} h2 {{ font-size:16px; margin:28px 0 10px; }}
.sub {{ color:var(--text-secondary); margin:0 0 18px; }}
.tiles {{ display:flex; gap:12px; flex-wrap:wrap; }}
.tile {{ background:var(--surface-2); border-radius:8px; padding:12px 16px; min-width:150px; }}
.tile b {{ display:block; font-size:24px; }} .tile span {{ color:var(--text-secondary); font-size:12px; }}
table {{ border-collapse:collapse; width:100%; }}
th, td {{ text-align:left; padding:7px 10px; border-bottom:1px solid var(--rule); vertical-align:top; }}
th {{ color:var(--text-secondary); font-weight:600; font-size:12px; }}
td:first-child {{ white-space:nowrap; }}
td.num {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.status.good {{ color:var(--good); }} .status.bad {{ color:var(--bad); font-weight:600; }}
svg {{ width:100%; max-width:720px; }} .axis {{ fill:var(--text-secondary); font-size:12px; }}
.value {{ fill:var(--text-primary); font-size:12px; }}
.legend {{ display:flex; gap:16px; margin:4px 0 8px; color:var(--text-secondary); font-size:12px; }}
.key i {{ display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:6px; vertical-align:-1px; }}
</style></head>
<body><div class="viz-root">
<h1>Incident agent: SLO dashboard</h1>
<p class="sub">Replay of {len(records)} recorded incidents. Model: {esc(str(records[0].get('model', 'see replay')) if records else '')}.
Objectives from Table 7.4; graded against each incident's postmortem.</p>
<div class="tiles">
<div class="tile"><b>{pages.get('alerts_firing', '-')} → {pages.get('pages', '-')}</b><span>firing alerts → pages after correlation</span></div>
<div class="tile"><b>{sum(r['top_match'] for r in records)}/{len(records)}</b><span>top hypothesis matched the postmortem</span></div>
<div class="tile"><b>{sum(r['tier1_auto'] for r in records)}</b><span>Tier 1 actions run automatically</span></div>
<div class="tile"><b>{sum(r['mitigated_by_action'] for r in records)}/{len(records)}</b><span>incidents where an allowed action helped</span></div>
</div>
<h2>Service-level objectives</h2>
<table><tr><th>Objective</th><th>This replay</th><th>Target</th><th>Status</th></tr>{slo_rows}</table>
<h2>Where each run spent its time</h2>
<div class="legend">{legend}</div>
{bar_chart(records, per)}
<h2>Runs</h2>
<table><tr><th>Incident</th><th>Pri.</th><th>Title</th><th>Brief</th><th>Tool calls</th>
<th>Top hypothesis</th><th>Proposed actions → action server</th><th>Slowest span</th></tr>{''.join(run_rows)}</table>
</div></body></html>"""
    out = RUNS / "dashboard.html"
    out.write_text(page)
    print(f"wrote {out.relative_to(LAB)}")
    for name, value, target, ok in slos(records):
        print(f"  {'met   ' if ok else 'MISSED'} {name:52s} {value:>18s}  target {target}")


if __name__ == "__main__":
    main()
