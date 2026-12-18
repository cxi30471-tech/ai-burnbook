# 🔥 BurnBook · AI 账本

**Your AI subscriptions are burning money. Keep the book.**

Every AI subscription, free trial, relay/API balance, bound card and renewal
date — in one local ledger. BurnBook tells you what renews next, which trial
is about to convert, which relay balance is running dry, and what your AI
habit actually costs per month and per year.

[中文说明](README.zh-CN.md) · MIT · Python 3.10+ · zero dependencies · local-first

```console
$ burnbook demo
Active subscriptions : 6
Monthly burn         : $66.00
Yearly projection    : $792.00
Paid in 2026 (logged): $50.00
Relay/API balances   : ¥42.50 + $21.95
By card (monthly):
  Gate                     $36.00
  Infini                   $20.00
  no card recorded         $10.00
Low balances: Relay A (Claude/GPT) $3.20

Coming up:
2026-12-17  🪫 low bal.   Relay A (Claude/GPT)              $3.20  today
2026-12-19  ⚠️ trial ends  Gemini                           $19.99  in 2d card ••1234
2026-12-20  ⚠️ trial ends  1Password                        $35.88  in 3d
2026-12-22  🔁 renews     ChatGPT                          $20.00  in 5d card ••1234
2026-12-29  🔁 renews     Claude                           $20.00  in 12d card ••5678
2027-01-07  🔁 renews     Midjourney                       $10.00  in 21d
```

## Why

Usage trackers show how much quota you burned. Nobody shows the **money**
side: the free trial that converts on Friday, the yearly plan renewing on a
card you forgot you bound, the relay balance that dies mid-task, the five
$20 subscriptions that quietly add up to $792 a year. BurnBook is that book.

- ⏰ **Trial & renewal radar** — what's due in the next 30 days, on which card
- 🪫 **Relay / API balances** — record them, or fetch them from NewAPI /
  sub2api-style balance endpoints (key stays in an env var, never on disk)
- 💳 **Bound-card records** — label + last 4 only; full card numbers are rejected
- 🔥 **Monthly burn & yearly projection** — normalised across weekly /
  monthly / quarterly / yearly cycles, grouped by card and category
- 🧾 **Payment log** — what you actually paid this year, not just projections
- 📅 **Calendar export** — `.ics` with a 3-day-before alarm for every trial
  end and renewal (Apple / Google Calendar)
- 🖼️ **Shareable report card** — one self-contained HTML file, screenshot-ready
- 🌐 **Local dashboard** — `burnbook serve`, add subscriptions from the browser
- 🔒 **Local-first** — one JSON file on your machine, no account, no telemetry,
  no credential scraping

## Install

```bash
pip install git+https://github.com/cxi30471-tech/ai-burnbook.git
# PyPI release coming; until then this installs straight from GitHub.
```

From source:

```bash
git clone https://github.com/cxi30471-tech/ai-burnbook.git
cd ai-burnbook
PYTHONPATH=src python3 -m ai_burnbook demo
```

## Quick start

```bash
burnbook demo                                   # fictional data, see it work
burnbook add ChatGPT --plan Plus --price 20 --renew 2026-12-22 \
  --card-label Infini --card-last4 1234
burnbook add Gemini --plan Advanced --price 19.99 --trial-end 2026-12-19
burnbook add-balance "Relay A" --balance 3.20 --low 5 \
  --base-url https://relay.example.com --key-env RELAY_A_KEY
burnbook due                                    # next 30 days
burnbook summary                                # monthly burn, by card
burnbook report -o report.html                  # shareable card
burnbook ics -o burnbook.ics                    # calendar reminders
burnbook serve                                  # http://127.0.0.1:8765
```

Refresh a relay balance (key read from the env var you named, never stored):

```bash
export RELAY_A_KEY=sk-...
burnbook fetch-balance "Relay A"
```

Your ledger lives at `~/.burnbook/ledger.json` (override with `--file` or
`$BURNBOOK_FILE`). It's plain JSON — back it up, sync it, diff it in Git.

## Privacy rules (enforced in code)

- Full card numbers are **rejected** — only a label and last 4 digits.
- API keys are **never written** to the ledger; only the env-var name is.
- No login scraping, no cookies, no telemetry. The only network call is the
  optional balance fetch to the base URL *you* recorded, with *your* key.

## Roadmap

- [ ] Preset catalogue (ChatGPT / Claude / Gemini / Cursor / Midjourney …)
      with one-command add
- [ ] More balance endpoints (OpenRouter, DeepSeek, SiliconFlow, …)
- [ ] Price-change tracking per subscription
- [ ] Annual "AI Wrapped" report card
- [ ] Agent Skill packaging (Claude Code / Codex) — ask your agent what's due
- [ ] Windows tray / macOS menu-bar companion

Issues and PRs welcome — especially balance-endpoint shapes from relays you
use, and presets for services in your country.

## License

MIT

## Community

- [LINUX DO](https://linux.do) — thanks to the LINUX DO community for feedback and support.
