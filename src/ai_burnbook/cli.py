"""BurnBook command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from .balance import fetch_balance
from .core import (
    CYCLES, default_ledger_path, due_items, empty_ledger, load_ledger, money,
    save_ledger, summary, to_csv, to_ics, validate_balance, validate_subscription,
)
from .report import render_report

VERSION = "0.1.0"


def demo_ledger(today: date) -> dict:
    def d(days: int) -> str:
        return (today + timedelta(days=days)).isoformat()

    ledger = empty_ledger()
    ledger["subscriptions"] = [
        validate_subscription({"name": "ChatGPT", "plan": "Plus", "price": 20, "cycle": "monthly",
                               "renew_date": d(5), "card_label": "Infini", "card_last4": "1234", "category": "Chat"}),
        validate_subscription({"name": "Claude", "plan": "Pro", "price": 20, "cycle": "monthly",
                               "renew_date": d(12), "card_label": "Gate", "card_last4": "5678", "category": "Chat"}),
        validate_subscription({"name": "Gemini", "plan": "Advanced (trial)", "price": 19.99, "cycle": "monthly",
                               "trial_end": d(2), "renew_date": d(2), "card_label": "Infini", "card_last4": "1234",
                               "category": "Chat"}),
        validate_subscription({"name": "Cursor", "plan": "Pro yearly", "price": 192, "cycle": "yearly",
                               "renew_date": d(140), "card_label": "Gate", "card_last4": "5678", "category": "Coding"}),
        validate_subscription({"name": "Midjourney", "plan": "Basic", "price": 10, "cycle": "monthly",
                               "renew_date": d(21), "auto_renew": False, "category": "Image"}),
        validate_subscription({"name": "1Password", "plan": "Individual (trial)", "price": 35.88, "cycle": "yearly",
                               "trial_end": d(3), "renew_date": d(3), "category": "Tools"}),
    ]
    ledger["balances"] = [
        validate_balance({"name": "Relay A (Claude/GPT)", "kind": "relay", "balance": 3.20,
                          "low_threshold": 5, "base_url": "https://relay.example.com", "key_env": "RELAY_A_KEY"}),
        validate_balance({"name": "DeepSeek API", "kind": "api", "balance": 42.50, "currency": "CNY",
                          "low_threshold": 10}),
        validate_balance({"name": "OpenRouter", "kind": "api", "balance": 18.75, "low_threshold": 5}),
    ]
    ledger["payments"] = [
        {"date": d(-25), "name": "ChatGPT Plus", "amount": 20, "currency": "USD", "card_last4": "1234"},
        {"date": d(-18), "name": "Claude Pro", "amount": 20, "currency": "USD", "card_last4": "5678"},
        {"date": d(-9), "name": "Midjourney Basic", "amount": 10, "currency": "USD", "card_last4": ""},
    ]
    return ledger


def _print_due(ledger: dict, today: date, days: int) -> None:
    items = due_items(ledger, today, days)
    if not items:
        print(f"Nothing due in the next {days} days. 🎉")
        return
    icons = {"trial_end": "⚠️ trial ends", "renewal": "🔁 renews   ", "low_balance": "🪫 low bal. "}
    for item in items:
        when = "today" if item["days_left"] == 0 else f"in {item['days_left']}d" if item["days_left"] > 0 else f"{abs(item['days_left'])}d ago"
        card = f" card ••{item['card_last4']}" if item["card_last4"] else ""
        print(f"{item['date'].isoformat()}  {icons[item['kind']]}  {item['name']:<28} "
              f"{money(item['amount'], item['currency']):>10}  {when}{card}")


def _print_summary(ledger: dict, today: date) -> None:
    stats = summary(ledger, today)
    def amounts(values: dict) -> str:
        return " + ".join(money(v, k) for k, v in sorted(values.items())) or "—"
    print(f"Active subscriptions : {stats['active_subscriptions']}")
    print(f"Monthly burn         : {amounts(stats['monthly_burn'])}")
    print(f"Yearly projection    : {amounts(stats['yearly_projection'])}")
    print(f"Paid in {today.year} (logged): {amounts(stats['paid_this_year'])}")
    print(f"Relay/API balances   : {amounts(stats['balances_total'])}")
    if stats["by_card"]:
        print("By card (monthly):")
        for card, values in sorted(stats["by_card"].items()):
            print(f"  {card:<24} {amounts(values)}")
    if stats["low_balances"]:
        print("Low balances: " + ", ".join(
            f"{b['name']} {money(float(b['balance']), b.get('currency', 'USD'))}" for b in stats["low_balances"]))


def serve(path: Path, host: str, port: int) -> None:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep the terminal clean
            pass

        def do_GET(self):
            ledger = load_ledger(path)
            body = render_report(ledger, date.today())
            form = """
<div class="card"><h2>➕ Add a subscription</h2>
<form method="post" action="/add">
<input name="name" placeholder="Name (e.g. ChatGPT)" required>
<input name="plan" placeholder="Plan (Plus)">
<input name="price" placeholder="Price" type="number" step="0.01" required>
<select name="currency"><option>USD</option><option>CNY</option><option>EUR</option><option>GBP</option></select>
<select name="cycle"><option>monthly</option><option>yearly</option><option>quarterly</option><option>weekly</option><option>trial</option><option>once</option></select>
<label>Renew <input name="renew_date" type="date"></label>
<label>Trial ends <input name="trial_end" type="date"></label>
<input name="card_label" placeholder="Card label">
<input name="card_last4" placeholder="Last 4" maxlength="4" pattern="[0-9]{4}">
<button type="submit">Add</button></form>
<p class="muted">Local only. Card numbers are never stored — label + last 4 at most.</p></div>
<style>input,select,button{margin:4px;padding:8px;border-radius:8px;border:1px solid #30363d;background:#0d1117;color:#e6edf3}
button{background:#238636;border-color:#238636;cursor:pointer}</style>
"""
            body = body.replace("<footer>", form + "<footer>")
            self._send(body)

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            fields = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode()).items() if v}
            ledger = load_ledger(path)
            try:
                sub = validate_subscription({
                    "name": fields.get("name", ""), "plan": fields.get("plan", ""),
                    "price": float(fields.get("price") or 0), "currency": fields.get("currency", "USD"),
                    "cycle": fields.get("cycle", "monthly"), "renew_date": fields.get("renew_date") or None,
                    "trial_end": fields.get("trial_end") or None, "card_label": fields.get("card_label", ""),
                    "card_last4": fields.get("card_last4", ""),
                })
                ledger["subscriptions"].append(sub)
                save_ledger(path, ledger)
            except (ValueError, TypeError) as exc:
                self._send(f"<p>⚠️ {exc}</p><p><a href='/'>Back</a></p>", status=400)
                return
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()

        def _send(self, body: str, status: int = 200):
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"BurnBook dashboard: http://{host}:{port}  (Ctrl+C to stop, ledger: {path})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="burnbook", description="BurnBook · AI 账本 — every AI subscription, trial, relay balance and renewal in one local ledger.")
    parser.add_argument("--file", type=Path, default=None, help="ledger JSON path (default ~/.burnbook/ledger.json or $BURNBOOK_FILE)")
    parser.add_argument("--version", action="version", version=f"burnbook {VERSION}")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("init", help="create an empty ledger")
    sub.add_parser("demo", help="write fictional demo data and print what's due")
    sub.add_parser("list", help="list subscriptions and balances")
    sub.add_parser("summary", help="monthly burn, yearly projection, by-card totals")
    p_due = sub.add_parser("due", help="trial ends, renewals and low balances coming up")
    p_due.add_argument("--days", type=int, default=30)

    p_add = sub.add_parser("add", help="add a subscription")
    p_add.add_argument("name")
    p_add.add_argument("--plan", default="")
    p_add.add_argument("--price", type=float, required=True)
    p_add.add_argument("--currency", default="USD")
    p_add.add_argument("--cycle", choices=CYCLES, default="monthly")
    p_add.add_argument("--renew", dest="renew_date", help="next renewal date YYYY-MM-DD")
    p_add.add_argument("--trial-end", dest="trial_end", help="trial end date YYYY-MM-DD")
    p_add.add_argument("--card-label", default="")
    p_add.add_argument("--card-last4", default="", help="last 4 digits only")
    p_add.add_argument("--category", default="AI")
    p_add.add_argument("--url", default="")
    p_add.add_argument("--no-auto-renew", action="store_true")

    p_bal = sub.add_parser("add-balance", help="record a relay/API balance")
    p_bal.add_argument("name")
    p_bal.add_argument("--balance", type=float, required=True)
    p_bal.add_argument("--currency", default="USD")
    p_bal.add_argument("--kind", default="relay", choices=("relay", "api", "credits"))
    p_bal.add_argument("--low", type=float, default=5.0, help="low-balance threshold")
    p_bal.add_argument("--base-url", default="")
    p_bal.add_argument("--key-env", default="", help="env var holding the API key (key itself is never stored)")

    p_pay = sub.add_parser("pay", help="log an actual payment")
    p_pay.add_argument("name")
    p_pay.add_argument("--amount", type=float, required=True)
    p_pay.add_argument("--currency", default="USD")
    p_pay.add_argument("--date", default=None)
    p_pay.add_argument("--card-last4", default="")

    p_fetch = sub.add_parser("fetch-balance", help="refresh a balance from its relay/API endpoint")
    p_fetch.add_argument("name")

    p_report = sub.add_parser("report", help="write a shareable HTML report card")
    p_report.add_argument("-o", "--out", type=Path, default=Path("burnbook-report.html"))
    p_ics = sub.add_parser("ics", help="export renewals/trial ends as a calendar file")
    p_ics.add_argument("-o", "--out", type=Path, default=Path("burnbook.ics"))
    p_csv = sub.add_parser("export-csv", help="export subscriptions as CSV")
    p_csv.add_argument("-o", "--out", type=Path, default=Path("burnbook.csv"))
    p_remove = sub.add_parser("remove", help="remove a subscription or balance by name")
    p_remove.add_argument("name")
    p_serve = sub.add_parser("serve", help="local web dashboard")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)

    args = parser.parse_args(argv)
    path = args.file or default_ledger_path()
    today = date.today()
    command = args.command or "summary"
    ledger = load_ledger(path)

    try:
        if command == "init":
            if path.exists():
                print(f"Ledger already exists: {path}")
            else:
                save_ledger(path, empty_ledger())
                print(f"Created {path}")
        elif command == "demo":
            save_ledger(path, demo_ledger(today))
            print(f"Demo ledger written to {path} (fictional data)\n")
            _print_summary(load_ledger(path), today)
            print("\nComing up:")
            _print_due(load_ledger(path), today, 30)
        elif command == "add":
            item = validate_subscription({
                "name": args.name, "plan": args.plan, "price": args.price, "currency": args.currency,
                "cycle": args.cycle, "renew_date": args.renew_date, "trial_end": args.trial_end,
                "card_label": args.card_label, "card_last4": args.card_last4, "category": args.category,
                "url": args.url, "auto_renew": not args.no_auto_renew,
            })
            ledger["subscriptions"].append(item)
            save_ledger(path, ledger)
            print(f"Added {item['name']} ({money(item['price'], item['currency'])}/{item['cycle']})")
        elif command == "add-balance":
            item = validate_balance({
                "name": args.name, "balance": args.balance, "currency": args.currency, "kind": args.kind,
                "low_threshold": args.low, "base_url": args.base_url, "key_env": args.key_env,
            })
            ledger["balances"].append(item)
            save_ledger(path, ledger)
            print(f"Recorded {item['name']}: {money(item['balance'], item['currency'])}")
        elif command == "pay":
            ledger["payments"].append({
                "date": args.date or today.isoformat(), "name": args.name, "amount": args.amount,
                "currency": args.currency, "card_last4": args.card_last4,
            })
            save_ledger(path, ledger)
            print(f"Logged payment: {args.name} {money(args.amount, args.currency)}")
        elif command == "fetch-balance":
            match = next((b for b in ledger["balances"] if b["name"].lower() == args.name.lower()), None)
            if not match:
                print(f"No balance named {args.name!r}", file=sys.stderr)
                return 1
            match["balance"] = fetch_balance(match)
            match["updated_at"] = today.isoformat()
            save_ledger(path, ledger)
            print(f"{match['name']}: {money(match['balance'], match.get('currency', 'USD'))}")
        elif command == "list":
            for s in ledger["subscriptions"]:
                print(f"{s['name']:<24} {s.get('plan', ''):<18} {money(float(s.get('price') or 0), s.get('currency', 'USD')):>10}/{s.get('cycle', 'monthly'):<9} renew {s.get('renew_date') or '—'}")
            for b in ledger["balances"]:
                print(f"{b['name']:<24} {'balance':<18} {money(float(b.get('balance') or 0), b.get('currency', 'USD')):>10}")
            if not ledger["subscriptions"] and not ledger["balances"]:
                print("Ledger is empty. Try: burnbook demo")
        elif command == "due":
            _print_due(ledger, today, args.days)
        elif command == "summary":
            _print_summary(ledger, today)
        elif command == "report":
            args.out.write_text(render_report(ledger, today), encoding="utf-8")
            print(f"Report written to {args.out}")
        elif command == "ics":
            args.out.write_text(to_ics(ledger, today), encoding="utf-8", newline="")
            print(f"Calendar written to {args.out} (import it into Apple/Google Calendar)")
        elif command == "export-csv":
            args.out.write_text(to_csv(ledger), encoding="utf-8")
            print(f"CSV written to {args.out}")
        elif command == "remove":
            before = len(ledger["subscriptions"]) + len(ledger["balances"])
            ledger["subscriptions"] = [s for s in ledger["subscriptions"] if s["name"].lower() != args.name.lower()]
            ledger["balances"] = [b for b in ledger["balances"] if b["name"].lower() != args.name.lower()]
            save_ledger(path, ledger)
            removed = before - len(ledger["subscriptions"]) - len(ledger["balances"])
            print(f"Removed {removed} item(s) named {args.name!r}")
        elif command == "serve":
            serve(path, args.host, args.port)
    except (ValueError, RuntimeError) as exc:
        print(f"⚠️ {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
