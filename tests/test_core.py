import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_burnbook.balance import parse_balance_payload
from ai_burnbook.cli import demo_ledger, main
from ai_burnbook.core import (
    add_months, due_items, empty_ledger, monthly_cost, next_renewal, summary,
    to_ics, validate_subscription,
)
from ai_burnbook.report import render_report

TODAY = date(2026, 12, 17)


def sub(**kwargs):
    base = {"name": "ChatGPT", "price": 20, "cycle": "monthly", "renew_date": "2026-12-22"}
    base.update(kwargs)
    return validate_subscription(base)


class TestDates(unittest.TestCase):
    def test_add_months_clamps_day(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(add_months(date(2026, 12, 17), 12), date(2027, 12, 17))

    def test_next_renewal_rolls_forward(self):
        item = sub(renew_date="2026-10-22")
        self.assertEqual(next_renewal(item, TODAY), date(2026, 12, 22))

    def test_no_auto_renew_stays_past(self):
        item = sub(renew_date="2026-10-22", auto_renew=False)
        self.assertEqual(next_renewal(item, TODAY), date(2026, 10, 22))


class TestCosts(unittest.TestCase):
    def test_yearly_normalises_to_monthly(self):
        self.assertEqual(monthly_cost(sub(price=192, cycle="yearly"), TODAY), 16)

    def test_trial_burns_nothing_until_it_converts(self):
        item = sub(trial_end="2026-12-19")
        self.assertEqual(monthly_cost(item, TODAY), 0)
        self.assertEqual(monthly_cost(item, date(2026, 12, 20)), 20)

    def test_cancelled_burns_nothing(self):
        self.assertEqual(monthly_cost(sub(status="cancelled"), TODAY), 0)

    def test_full_card_number_rejected(self):
        with self.assertRaises(ValueError):
            sub(card_last4="1234567890123456")


class TestDueAndSummary(unittest.TestCase):
    def setUp(self):
        self.ledger = demo_ledger(TODAY)

    def test_trial_end_reported_once(self):
        items = due_items(self.ledger, TODAY, 30)
        gemini = [i for i in items if i["name"] == "Gemini"]
        self.assertEqual(len(gemini), 1)
        self.assertEqual(gemini[0]["kind"], "trial_end")
        self.assertEqual(gemini[0]["days_left"], 2)

    def test_low_balance_flagged(self):
        kinds = {(i["name"], i["kind"]) for i in due_items(self.ledger, TODAY, 30)}
        self.assertIn(("Relay A (Claude/GPT)", "low_balance"), kinds)

    def test_summary_groups_by_currency_and_card(self):
        stats = summary(self.ledger, TODAY)
        self.assertGreater(stats["monthly_burn"]["USD"], 0)
        self.assertIn("Infini", stats["by_card"])
        self.assertEqual(stats["balances_total"]["CNY"], 42.50)

    def test_ics_has_alarm(self):
        ics = to_ics(self.ledger, TODAY)
        self.assertIn("BEGIN:VALARM", ics)
        self.assertIn("Trial ends: Gemini", ics)

    def test_report_renders_and_escapes(self):
        ledger = empty_ledger()
        ledger["subscriptions"].append(sub(name="<script>alert(1)</script>"))
        page = render_report(ledger, TODAY)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("BurnBook", page)


class TestBalanceParsing(unittest.TestCase):
    def test_generic_remaining(self):
        self.assertEqual(parse_balance_payload({"data": {"remaining": 12.5}}), 12.5)

    def test_newapi_quota_units(self):
        self.assertEqual(parse_balance_payload({"data": {"total_available": 1_500_000}}), 3.0)

    def test_unknown_shape(self):
        self.assertIsNone(parse_balance_payload({"hard_limit_usd": 100}))


class TestCli(unittest.TestCase):
    def test_demo_add_due_flow(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.json")
            self.assertEqual(main(["--file", path, "demo"]), 0)
            self.assertEqual(main(["--file", path, "add", "Claude", "--price", "20",
                                   "--renew", "2027-01-01", "--card-last4", "9999"]), 0)
            self.assertEqual(main(["--file", path, "due", "--days", "30"]), 0)
            self.assertEqual(main(["--file", path, "summary"]), 0)


if __name__ == "__main__":
    unittest.main()
