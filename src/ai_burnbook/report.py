"""Self-contained HTML report / shareable annual card. No external assets."""

from __future__ import annotations

import html
from datetime import date

from .core import due_items, money, monthly_cost, summary

CSS = """
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,'Segoe UI',Roboto,'PingFang SC','Microsoft YaHei',sans-serif;
background:#0d1117;color:#e6edf3;padding:32px 16px}.wrap{max-width:880px;margin:0 auto}
.card{background:linear-gradient(135deg,#161b22,#1c2333);border:1px solid #30363d;border-radius:16px;padding:28px;margin-bottom:20px}
h1{margin:0 0 4px;font-size:28px}h2{margin:0 0 14px;font-size:18px;color:#f0f6fc}
.sub{color:#8b949e;margin:0 0 20px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}
.stat{background:#0d1117;border:1px solid #30363d;border-radius:12px;padding:16px}
.stat .label{color:#8b949e;font-size:13px}.stat .value{font-size:26px;font-weight:700;margin-top:6px}
.warn{color:#f85149}.soon{color:#d29922}.ok{color:#3fb950}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:8px 6px;border-bottom:1px solid #21262d;text-align:left}
th{color:#8b949e;font-weight:600}.right{text-align:right}.muted{color:#8b949e}
footer{color:#8b949e;font-size:13px;text-align:center;padding:8px}
.bar{height:8px;background:#21262d;border-radius:4px;overflow:hidden}.bar i{display:block;height:100%;background:#f778ba}
"""


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


def _amounts(amounts: dict) -> str:
    if not amounts:
        return "—"
    return " + ".join(money(v, k) for k, v in sorted(amounts.items()))


def render_report(ledger: dict, today: date) -> str:
    stats = summary(ledger, today)
    due = due_items(ledger, today, 30)
    active = [s for s in ledger["subscriptions"] if s.get("status", "active") == "active"]
    active.sort(key=lambda s: monthly_cost(s, today), reverse=True)
    max_cost = max([monthly_cost(s, today) for s in active] + [0.01])

    kind_labels = {"trial_end": "⚠️ Trial ends", "renewal": "🔁 Renews", "low_balance": "🪫 Low balance"}

    def when(days_left: int) -> str:
        if days_left == 0:
            return "today"
        if days_left > 0:
            return f"in {days_left}d"
        return f"{abs(days_left)}d ago"

    def urgency(days_left: int) -> str:
        if days_left <= 3:
            return "warn"
        if days_left <= 7:
            return "soon"
        return "muted"

    due_rows = "".join(
        f"<tr><td>{_esc(i['date'].isoformat())}</td><td>{_esc(i['name'])}</td>"
        f"<td>{kind_labels[i['kind']]}</td>"
        f"<td class='right'>{_esc(money(i['amount'], i['currency']))}</td>"
        f"<td class='right {urgency(i['days_left'])}'>{when(i['days_left'])}</td></tr>"
        for i in due
    ) or "<tr><td colspan='5' class='muted'>Nothing due in the next 30 days. 🎉</td></tr>"

    sub_rows = "".join(
        f"<tr><td>{_esc(s['name'])}{(' · ' + _esc(s['plan'])) if s.get('plan') else ''}</td>"
        f"<td>{_esc(s.get('cycle', 'monthly'))}</td>"
        f"<td class='right'>{_esc(money(float(s.get('price') or 0), s.get('currency', 'USD')))}</td>"
        f"<td class='right'>{_esc(money(monthly_cost(s, today), s.get('currency', 'USD')))}/mo</td>"
        f"<td style='width:22%'><div class='bar'><i style='width:{monthly_cost(s, today) / max_cost * 100:.0f}%'></i></div></td></tr>"
        for s in active
    ) or "<tr><td colspan='5' class='muted'>No active subscriptions recorded yet.</td></tr>"

    bal_rows = "".join(
        f"<tr><td>{_esc(b['name'])}</td><td>{_esc(b.get('kind', 'relay'))}</td>"
        f"<td class='right {'warn' if float(b.get('balance') or 0) <= float(b.get('low_threshold') or 0) else 'ok'}'>"
        f"{_esc(money(float(b.get('balance') or 0), b.get('currency', 'USD')))}</td></tr>"
        for b in ledger["balances"]
    ) or "<tr><td colspan='3' class='muted'>No relay/API balances recorded yet.</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BurnBook · AI Ledger — {today.year} report</title><style>{CSS}</style></head><body><div class="wrap">
<div class="card"><h1>🔥 BurnBook · AI 账本</h1>
<p class="sub">My AI subscriptions, trials, relay balances and renewals — {today.isoformat()}</p>
<div class="grid">
<div class="stat"><div class="label">Monthly burn</div><div class="value">{_esc(_amounts(stats['monthly_burn']))}</div></div>
<div class="stat"><div class="label">Yearly projection</div><div class="value">{_esc(_amounts(stats['yearly_projection']))}</div></div>
<div class="stat"><div class="label">Paid in {today.year} (recorded)</div><div class="value">{_esc(_amounts(stats['paid_this_year']))}</div></div>
<div class="stat"><div class="label">Active subscriptions</div><div class="value">{stats['active_subscriptions']}</div></div>
<div class="stat"><div class="label">Relay / API balances</div><div class="value">{_esc(_amounts(stats['balances_total']))}</div></div>
<div class="stat"><div class="label">Due in 30 days</div><div class="value {'warn' if due else 'ok'}">{len(due)}</div></div>
</div></div>
<div class="card"><h2>⏰ Coming up (next 30 days)</h2>
<table><tr><th>Date</th><th>Name</th><th>Event</th><th class="right">Amount</th><th class="right">When</th></tr>{due_rows}</table></div>
<div class="card"><h2>🧾 Subscriptions by monthly burn</h2>
<table><tr><th>Name</th><th>Cycle</th><th class="right">Price</th><th class="right">Monthly</th><th></th></tr>{sub_rows}</table></div>
<div class="card"><h2>🪙 Relay / API balances</h2>
<table><tr><th>Name</th><th>Kind</th><th class="right">Balance</th></tr>{bal_rows}</table></div>
<footer>Generated locally by BurnBook · your ledger never leaves your machine · github.com/cxi30471-tech/ai-burnbook</footer>
</div></body></html>
"""
