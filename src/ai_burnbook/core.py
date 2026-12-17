"""Core ledger logic for BurnBook. Pure standard library, local-first."""

from __future__ import annotations

import calendar
import csv
import io
import json
import os
import secrets
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

CYCLE_MONTHS = {"weekly": 0.25, "monthly": 1, "quarterly": 3, "yearly": 12}
CYCLES = tuple(CYCLE_MONTHS) + ("trial", "once")
STATUSES = ("active", "paused", "cancelled")


def default_ledger_path() -> Path:
    env = os.environ.get("BURNBOOK_FILE")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".burnbook" / "ledger.json"


def empty_ledger() -> dict:
    return {"version": 1, "subscriptions": [], "balances": [], "payments": []}


def load_ledger(path: Path) -> dict:
    if not path.exists():
        return empty_ledger()
    data = json.loads(path.read_text(encoding="utf-8"))
    ledger = empty_ledger()
    for key in ledger:
        if key in data:
            ledger[key] = data[key]
    return ledger


def save_ledger(path: Path, ledger: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def add_months(day: date, months: float) -> date:
    if months == 0.25:  # weekly
        return day + timedelta(days=7)
    whole = int(months)
    month_index = day.month - 1 + whole
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last_day))


def next_renewal(sub: dict, today: date) -> date | None:
    """Next charge date. Rolls forward past renewals for auto-renewing plans."""
    renew = parse_date(sub.get("renew_date"))
    if renew is None:
        return None
    cycle = sub.get("cycle", "monthly")
    if cycle not in CYCLE_MONTHS or not sub.get("auto_renew", True):
        return renew
    guard = 0
    while renew < today and guard < 1000:
        renew = add_months(renew, CYCLE_MONTHS[cycle])
        guard += 1
    return renew


def monthly_cost(sub: dict, today: date) -> float:
    """Normalised monthly burn. Trials and one-offs burn 0 until they convert."""
    if sub.get("status", "active") != "active":
        return 0.0
    cycle = sub.get("cycle", "monthly")
    if cycle not in CYCLE_MONTHS:
        return 0.0
    trial_end = parse_date(sub.get("trial_end"))
    if trial_end and trial_end >= today:
        return 0.0
    return float(sub.get("price") or 0) / CYCLE_MONTHS[cycle]


def validate_subscription(sub: dict) -> dict:
    if not sub.get("name"):
        raise ValueError("subscription needs a name")
    if sub.get("cycle", "monthly") not in CYCLES:
        raise ValueError(f"cycle must be one of {', '.join(CYCLES)}")
    if sub.get("status", "active") not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    last4 = str(sub.get("card_last4") or "")
    if last4 and (len(last4) != 4 or not last4.isdigit()):
        raise ValueError("card_last4 must be exactly 4 digits (never store a full card number)")
    for field in ("start_date", "renew_date", "trial_end"):
        if sub.get(field):
            parse_date(sub[field])  # raises on bad format
    sub.setdefault("id", new_id("sub"))
    sub.setdefault("currency", "USD")
    sub.setdefault("category", "AI")
    sub.setdefault("status", "active")
    sub.setdefault("auto_renew", True)
    return sub


def validate_balance(item: dict) -> dict:
    if not item.get("name"):
        raise ValueError("balance needs a name")
    item.setdefault("id", new_id("bal"))
    item.setdefault("kind", "relay")
    item.setdefault("currency", "USD")
    item.setdefault("balance", 0.0)
    item.setdefault("low_threshold", 5.0)
    return item


def due_items(ledger: dict, today: date, within_days: int = 30) -> list[dict]:
    """Upcoming trial ends, renewals and low balances, soonest first."""
    horizon = today + timedelta(days=within_days)
    items: list[dict] = []
    for sub in ledger["subscriptions"]:
        if sub.get("status", "active") != "active":
            continue
        trial_end = parse_date(sub.get("trial_end"))
        if trial_end and trial_end <= horizon:
            items.append({
                "kind": "trial_end", "date": trial_end, "name": sub["name"],
                "amount": float(sub.get("price") or 0), "currency": sub.get("currency", "USD"),
                "card_last4": sub.get("card_last4") or "", "auto_renew": bool(sub.get("auto_renew", True)),
                "days_left": (trial_end - today).days,
            })
            continue  # a trial ending is the event; don't double-report its renewal
        renew = next_renewal(sub, today)
        if renew and renew <= horizon:
            items.append({
                "kind": "renewal", "date": renew, "name": sub["name"],
                "amount": float(sub.get("price") or 0), "currency": sub.get("currency", "USD"),
                "card_last4": sub.get("card_last4") or "", "auto_renew": bool(sub.get("auto_renew", True)),
                "days_left": (renew - today).days,
            })
    for bal in ledger["balances"]:
        if float(bal.get("balance") or 0) <= float(bal.get("low_threshold") or 0):
            items.append({
                "kind": "low_balance", "date": today, "name": bal["name"],
                "amount": float(bal.get("balance") or 0), "currency": bal.get("currency", "USD"),
                "card_last4": "", "auto_renew": False, "days_left": 0,
            })
    return sorted(items, key=lambda x: (x["date"], x["name"]))


def summary(ledger: dict, today: date) -> dict:
    monthly: dict[str, float] = defaultdict(float)
    by_card: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    by_category: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    active = [s for s in ledger["subscriptions"] if s.get("status", "active") == "active"]
    for sub in active:
        cost = monthly_cost(sub, today)
        if cost:
            cur = sub.get("currency", "USD")
            monthly[cur] += cost
            card = sub.get("card_label") or (f"••{sub['card_last4']}" if sub.get("card_last4") else "no card recorded")
            by_card[card][cur] += cost
            by_category[sub.get("category", "AI")][cur] += cost
    paid_this_year: dict[str, float] = defaultdict(float)
    for pay in ledger["payments"]:
        when = parse_date(pay.get("date"))
        if when and when.year == today.year:
            paid_this_year[pay.get("currency", "USD")] += float(pay.get("amount") or 0)
    return {
        "active_subscriptions": len(active),
        "monthly_burn": dict(monthly),
        "yearly_projection": {cur: amt * 12 for cur, amt in monthly.items()},
        "paid_this_year": dict(paid_this_year),
        "by_card": {k: dict(v) for k, v in by_card.items()},
        "by_category": {k: dict(v) for k, v in by_category.items()},
        "balances_total": _sum_balances(ledger),
        "low_balances": [b for b in ledger["balances"]
                         if float(b.get("balance") or 0) <= float(b.get("low_threshold") or 0)],
    }


def _sum_balances(ledger: dict) -> dict[str, float]:
    totals: dict[str, float] = defaultdict(float)
    for bal in ledger["balances"]:
        totals[bal.get("currency", "USD")] += float(bal.get("balance") or 0)
    return dict(totals)


def money(amount: float, currency: str = "USD") -> str:
    symbol = {"USD": "$", "CNY": "¥", "EUR": "€", "GBP": "£", "JPY": "¥", "HKD": "HK$"}.get(currency, currency + " ")
    return f"{symbol}{amount:,.2f}"


def to_csv(ledger: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["name", "plan", "price", "currency", "cycle", "renew_date", "trial_end",
                     "card_label", "card_last4", "auto_renew", "category", "status"])
    for sub in ledger["subscriptions"]:
        writer.writerow([sub.get(k, "") for k in
                         ("name", "plan", "price", "currency", "cycle", "renew_date", "trial_end",
                          "card_label", "card_last4", "auto_renew", "category", "status")])
    return out.getvalue()


def to_ics(ledger: dict, today: date, within_days: int = 365) -> str:
    """Calendar file with a 3-day-before alarm for every trial end and renewal."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//BurnBook//AI Ledger//EN"]
    for item in due_items(ledger, today, within_days):
        if item["kind"] == "low_balance":
            continue
        stamp = item["date"].strftime("%Y%m%d")
        label = "Trial ends" if item["kind"] == "trial_end" else "Renews"
        card = f" on card ••{item['card_last4']}" if item["card_last4"] else ""
        lines += [
            "BEGIN:VEVENT",
            f"UID:{item['kind']}-{item['name']}-{stamp}@burnbook.local",
            f"DTSTART;VALUE=DATE:{stamp}",
            f"SUMMARY:{label}: {item['name']} ({money(item['amount'], item['currency'])})",
            f"DESCRIPTION:{item['name']} {label.lower()} {money(item['amount'], item['currency'])}{card}. Recorded in BurnBook.",
            "BEGIN:VALARM", "TRIGGER:-P3D", "ACTION:DISPLAY",
            f"DESCRIPTION:{item['name']} {label.lower()} in 3 days",
            "END:VALARM", "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
