from copy import deepcopy
from decimal import Decimal as D
from pathlib import Path
import unittest

from analyzer.contract import ContractError, migrate, read_json, validate
from analyzer.economy import estimate
from analyzer.public import public_strategy
from analyzer.render import get_locales, render_html
from analyzer.review import decide, digest, publication_status, review_page

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/economy-complete.json"


class MarketReviewTests(unittest.TestCase):
    def setUp(self):
        self.data = migrate(read_json(FIXTURE))
        self.e = self.data["economy"]
        self.price = self.e["items"][0]["price"]

    def summary(self):
        return estimate(validate(self.data)["economy"])

    def test_price_context_and_conversion(self):
        for key in ("league", "patch", "realm"):
            bad = deepcopy(self.data)
            bad["economy"]["items"][1]["price"][key] += "-different"
            with self.assertRaisesRegex(ContractError, "incompatible_price_context"):
                validate(bad)
        self.price.update(rateToDivine=D("0.25"))
        with self.assertRaisesRegex(ContractError, "incompatible_currency_rate"):
            self.summary()
        self.price.update(currency="synthetic shard", unitPrice=D("200.00"))
        self.assertEqual(self.summary()["hourlyRegular"], D(6))
        self.assertEqual(self.summary()["hourlyWithJackpot"], D(26))
        self.e["items"][1]["price"]["currency"] = "synthetic shard"
        with self.assertRaisesRegex(ContractError, "conflicting_currency_rates"):
            self.summary()
        self.e["items"][1]["price"]["currency"] = "divine"
        self.price["unitPrice"] = D("200.03")
        self.assertEqual(self.summary()["hourlyRegular"], D("6.0015"))
        for key in ("sourceUrl", "valuedAt", "rateToDivine"):
            old = self.price[key]
            self.price[key] = None
            self.assertIsNone(self.summary()["netWithJackpot"])
            self.price[key] = old

    def test_observation_identity_and_price_dates(self):
        for item in self.e["items"]:
            item["observationId"] = "same-drop"
        with self.assertRaisesRegex(ContractError,"duplicate_drop_observation"):
            self.summary()
        self.e["items"][1]["observationId"] = "another-drop"
        self.e["items"][1]["price"]["valuedAt"] = "2020-01-01T00:00:00Z"
        with self.assertRaisesRegex(ContractError,"mixed_valuation_dates"):
            self.summary()
        self.e["historicalRevaluation"] = True
        self.assertTrue(self.summary()["historicalRevaluation"])

    def test_same_drop_with_a_new_row_id(self):
        duplicate = deepcopy(self.e["items"][0])
        duplicate["id"] += "-copy"
        self.e["items"].append(duplicate)
        with self.assertRaisesRegex(ContractError,"ambiguous_duplicate_drop"):
            self.summary()
        self.e["items"][0]["observationId"]="drop-a"
        duplicate["observationId"]="drop-b"
        self.assertEqual(self.summary()["regularSubtotal"],D("100"))

    def test_partial_and_missing_inputs(self):
        self.e["coverage"] = "partial"
        self.assertIsNone(self.summary()["netRegular"])
        self.assertEqual(self.summary()["regularSubtotal"], D(50))
        self.e["coverage"] = "complete"
        for duration in (0, None):
            self.e["durationHours"] = duration
            self.assertIsNone(self.summary()["hourlyRegular"])
            self.assertEqual(self.summary()["netRegular"], D(30))
        self.e["costs"].clear()
        self.assertIsNone(self.summary()["netRegular"])

    def test_required_cost_removed_and_author_only(self):
        messages = get_locales()["zh-CN"]
        def html():
            return render_html(public_strategy(validate(self.data)), "standard-full", "zh-CN", messages)
        self.assertIn(messages["market_estimate"], html())
        self.e["requiredCostIds"] = [self.e["costs"][0]["id"], "missing-tablet"]
        self.assertIsNone(self.summary()["hourlyWithJackpot"])
        self.e.update(items=[], costs=[], basis="author_reported", authorClaim=self.data["title"])
        result = self.summary()
        self.assertEqual(result["authorClaim"], self.data["title"])
        self.assertFalse(result["marketValued"])
        self.assertIn(messages["author_reported"], html())
        self.assertNotIn(messages["hourly_regular"], html())
        self.assertIsNone(result["netRegular"])

    def test_allocated_cost_and_comparable_price(self):
        self.e["costs"][0].update(amountDivine=None,
                                 allocation=dict(purchaseDivine=100, totalUses=10, sampleUses=2))
        self.e["items"][0]["requiresComparable"] = True
        self.assertIsNone(self.summary()["hourlyRegular"])
        self.price.update(attributes={"roll": "synthetic"}, comparableRange=[49, 51])
        self.assertEqual(self.summary()["hourlyRegular"], D(6))

    def test_decisions_and_revisions(self):
        initial = digest(self.data)
        signed = decide(self.data, initial, "Synthetic reviewer", "approved")
        self.assertEqual(publication_status(validate(signed)), "approved")
        signed["title"]["en"] += " revised"
        self.assertEqual(validate(signed)["review"]["humanStatus"], "not_reviewed")
        with self.assertRaisesRegex(ContractError, "manual_review_pending"):
            publication_status(signed)
        with self.assertRaisesRegex(ContractError, "review_content_changed"):
            decide(signed, initial, "Test", "approved")
        rejected = decide(signed, digest(signed), "Test", "rejected")
        with self.assertRaisesRegex(ContractError, "manual_review_pending"):
            publication_status(rejected)
        self.assertIn("Changes since", review_page(signed, self.data))
