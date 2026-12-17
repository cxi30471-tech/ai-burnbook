# Changelog

## 0.1.0 — 2026-12-17

First release.

- Local JSON ledger for AI subscriptions, trials, relay/API balances,
  bound-card records (label + last 4 only) and payment log
- `due` radar: trial ends, renewals and low balances in the next N days
- `summary`: monthly burn and yearly projection by currency, card and category
- `report`: self-contained shareable HTML report card
- `ics`: calendar export with 3-day-before alarms
- `fetch-balance`: NewAPI / sub2api-style balance endpoints, key from env var
- `serve`: local web dashboard with add-subscription form
- `demo`: fictional data so you can see it work in 10 seconds
