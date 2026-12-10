from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from analyzer.contract import ContractError, LANGUAGES, ROOT, read_json, validate
from analyzer.public import public_strategy
from analyzer.render import TEMPLATES, export, get_locales, render_html


def fixture(name="mapping"):
    return read_json(ROOT / "fixtures" / f"{name}.json")


class ContractTests(unittest.TestCase):
    def test_all_fixtures_validate(self):
        for path in sorted((ROOT / "fixtures").glob("*.json")):
            with self.subTest(path=path.name):
                data = read_json(path)
                if data["schemaVersion"] == "2.0.0":
                    from analyzer.plan import validate_plan
                    self.assertTrue(validate_plan(data, path.parent)[0]["demo"])
                else:
                    self.assertTrue(validate(data)["demo"])

    def test_invalid_inputs(self):
        data = fixture()
        master = data["modules"]["master"]
        tree = data["modules"]["trees"][0]
        cases = (
            (data, "schemaVersion", "99.0.0", "unsupported_schema_version"),
            (master, "selectedIds", master["selectedIds"] + ["demo-master-2"], "schema_validation_failed"),
            (master, "selectedIds", [master["selectedIds"][0]] * 4, "schema_validation_failed"),
            (master, "selectedIds", ["missing", *master["selectedIds"][1:]], "unknown_master_selection"),
            (tree, "selections", [{"nodeId": "invalid", "rank": 1, "factId": "f2"}], "invalid_node_or_rank"),
            (tree, "version", "unavailable", "unknown_tree_version"),
            (tree, "selections", [{"nodeId": "demo-node-0-1", "rank": 1, "factId": "f2"}],
             "disconnected_selection"),
            (data["economy"], "durationHours", -1, "schema_validation_failed"),
            (data["modules"], "highlights", ["unknown"], "unknown_fact_reference"),
            (data["title"], "zh-TW", " ", "blank_translation"),
            (data["review"], "humanStatus", "approved", "schema_validation_failed"),
        )
        for target, key, value, error in cases:
            with self.subTest(key=key, error=error):
                with patch.dict(target, {key: value}):
                    with self.assertRaisesRegex(ContractError, error):
                        validate(data)

        paid = fixture("economy-complete")
        paid["economy"]["items"][0]["price"]["realm"] = "different-realm"
        with self.assertRaisesRegex(ContractError, "incompatible_price_context"):
            validate(paid)

    def test_economy(self):
        complete = fixture("economy-complete")
        economy = public_strategy(validate(complete))["economy"]
        self.assertEqual(economy["hourlyRegular"], Decimal(6))
        self.assertEqual(economy["hourlyWithJackpot"], Decimal(26))
        self.assertEqual(economy["jackpotSubtotal"], Decimal(100))
        without_cost = public_strategy(validate(fixture("economy-missing-cost")))["economy"]
        self.assertIsNone(without_cost["netRegular"])
        self.assertIsNone(without_cost["hourlyWithJackpot"])
        self.assertFalse(without_cost["completeCosts"])

        complete["economy"]["durationHours"] = None
        economy = public_strategy(validate(complete))["economy"]
        self.assertEqual(economy["netRegular"], Decimal(30))
        self.assertIsNone(economy["hourlyRegular"])
        complete["economy"]["basis"] = "author_reported"
        self.assertIsNone(public_strategy(validate(complete))["economy"]["netRegular"])


class RenderTests(unittest.TestCase):
    def test_projection_and_template_branches(self):
        raw = fixture()
        raw.update(schemaVersion="1.1.0", internal={"evidence": {"private-marker": {"source":"test", "locator":"line 1"}}})
        raw["facts"][0]["evidenceIds"] = ["private-marker"]
        raw["attribution"]["sourceUrl"] = "https://internal.invalid/private-marker"
        raw["mechanics"].append("<unknown>")
        raw["title"]["en"] = "<script>Title</script>"
        data = public_strategy(validate(raw))
        strings = get_locales()
        self.assertNotIn("private-marker", json.dumps(data, ensure_ascii=False, default=str))

        for locale in LANGUAGES:
            for template in TEMPLATES:
                with self.subTest(locale=locale, template=template):
                    html = render_html(data, template, locale, strings[locale])
                    self.assertNotIn("private-marker", html)
                    self.assertEqual(html.count('class="watermark"'), 1)
                    self.assertEqual(html.count('class="graph"'), 4 if template == "standard-full" else 3)
                    self.assertIn("&lt;unknown&gt;", html)
                    self.assertNotIn("<script>Title</script>", html)
                    if template != "atlas-large":
                        self.assertEqual(html.count('class="master-slot'), 12)
                        self.assertEqual(html.count('class="master-slot picked"'), 4)
                    else:
                        self.assertNotIn("master-slot picked", html)

        boss = public_strategy(validate(fixture("bossing")))
        for template in TEMPLATES:
            html = render_html(boss, template, "en", strings["en"])
            self.assertNotIn('class="graph"', html)
            self.assertIn("Not Applicable" if template == "atlas-large" else "Boss setup", html)

    def test_missing_locale_key_fails(self):
        raw = fixture()
        messages = get_locales()["en"].copy()
        del messages["master"]
        with self.assertRaisesRegex(ContractError, "missing_translation"):
            render_html(public_strategy(validate(raw)), "compact-strategy", "en", messages)

    def test_excessive_height_leaves_no_manifest(self):
        data = deepcopy(fixture())
        data["facts"][3]["text"]["en"] = "Verbose content " * 9000
        with TemporaryDirectory() as directory:
            output = Path(directory) / "overflow"
            with self.assertRaisesRegex(ContractError, "layout_overflow"):
                export(public_strategy(validate(data)), output, ("standard-full",), ("en",))
            self.assertFalse(output.exists())
