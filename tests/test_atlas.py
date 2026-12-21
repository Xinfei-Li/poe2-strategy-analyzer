from copy import deepcopy
from contextlib import redirect_stderr
from io import StringIO
import unittest

from analyzer.contract import ContractError, ROOT, read_json, registry_for, validate
from analyzer.offline import main
from analyzer.public import public_strategy
from analyzer.render import get_locales, render_html, TEMPLATES


class AtlasTests(unittest.TestCase):
    def setUp(self):
        self.data = read_json(ROOT / "fixtures/atlas.json")
        self.trees = self.data["modules"]["trees"]

    def html(self, locale="zh-CN"):
        return render_html(public_strategy(validate(self.data)), "standard-full",
                           locale, get_locales()[locale])

    def test_retired_options(self):
        self.assertEqual(list(TEMPLATES), ["standard-full"])
        for name in ("all", "compact-strategy", "atlas-large"):
            err = StringIO()
            with redirect_stderr(err), self.assertRaises(SystemExit):
                main(["render", "input", "--templates", name, "--out", "out"])
            self.assertIn("retired", err.getvalue())
            self.assertFalse((ROOT / "templates" / (name + ".html")).exists())

    def test_context_and_legacy(self):
        for realm in ("CN", "TW"):
            self.data["game"]["realm"] = realm
            self.assertEqual(registry_for(validate(self.data))["trees"]["main"]["budget"], 75)
        for key in ("realm", "league", "patch", "registryVersion"):
            raw = deepcopy(self.data)
            raw["game"][key] = "other"
            with self.assertRaisesRegex(ContractError, "registry_unavailable"):
                validate(raw)
        self.assertTrue(validate(read_json(ROOT / "fixtures/mapping.json"))["demo"])

    def test_tablet_labels(self):
        tablets = self.data["modules"]["tablets"]
        tablets.update(status="provided", tabletIds=["BreachAugment"], factIds=[])
        self.assertIn("裂隙石板", self.html())
        self.assertIn("裂痕碑牌", self.html("zh-TW"))
        tablets["tabletIds"] = ["unregistered"]
        with self.assertRaisesRegex(ContractError, "unknown_tablet"):
            validate(self.data)

    def test_limits(self):
        for tree in self.trees:
            budget = registry_for(self.data)["trees"][tree["treeId"]]["budget"]
            saved = tree["selections"]
            tree["selections"] = [dict(nodeId=f"pending-{i+1}", rank=1, factId="f2")
                                  for i in range(budget + 1)]
            with self.assertRaisesRegex(ContractError, "tree_budget_exceeded"):
                validate(self.data)
            tree["selections"] = saved
        self.trees[-1]["selections"][0]["nodeId"] = "invented"
        with self.assertRaisesRegex(ContractError, "invalid_node"):
            validate(self.data)

    def test_selection_and_translation(self):
        self.data.pop("demoRealms")
        self.data.update(demo=False, projectTranslation=True)
        html = self.html()
        for term in ("项目译文", "缝合血肉", "敕令余波", "万古激化", "8 / 75"):
            self.assertIn(term, html)
        self.assertIn('<span class="dim">陈年腐化</span>', html)
        self.assertIn('<span class="lit">缝合血肉</span>', html)
        self.assertIn("血肉縫補", self.html("zh-TW"))

    def test_demo_realms_and_date(self):
        for locale, realm in (("zh-CN", "国服"), ("zh-TW", "台服")):
            html = self.html(locale)
            self.assertIn(f"<strong>{realm}</strong>", html)
            self.assertIn("2026/12/21", html)
        self.data["demo"] = False
        with self.assertRaisesRegex(ContractError, "synthetic_only"):
            validate(self.data)
        self.data.pop("demoRealms")
        self.assertIn("<strong>陸服</strong>", self.html("zh-TW"))

    def test_geometry_and_legend(self):
        dto = public_strategy(validate(self.data))
        self.assertNotIn("poe2db.tw", str(dto))
        graph = dto["trees"][0]["diagram"]
        self.assertEqual(len(graph["points"]), 76)
        self.assertEqual(len(graph["edges"]), 99)
        self.assertEqual(len({(n["x"], n["y"]) for n in graph["points"]}), 76)
        self.assertEqual(len([n for n in graph["legend"] if n.get("major")]), 30)
        for node in graph["points"][:-1]:
            for locale in ("zh-CN", "zh-TW"):
                self.assertRegex(node["label"][locale], "[一-鿿]")
            if node["selected"]:
                self.assertIn(node, graph["legend"])
        for tree in dto["trees"][2:]:
            slots = tree["diagram"]["slots"]
            self.assertEqual(len(slots), 12)
            self.assertEqual(sum(slot["selected"] for slot in slots), tree["spent"])
        html = self.html()
        self.assertEqual(html.count('class="atlas-map"'), 2)
        self.assertEqual(html.count('class="rune-board"'), 2)
        self.assertIn('class="atlas-dot lit"', html)

    def test_missing_and_inapplicable(self):
        self.trees.clear()
        self.data["mechanics"] = []
        self.assertIn("未知", self.html())
        self.data["strategyType"] = "bossing"
        self.assertNotIn("tree-section", self.html())
        self.trees.append(dict(id="a", kind="atlas", status="not_provided", treeId=None,
                               version=None, mechanicId=None, selections=[], factIds=[]))
        self.assertIn("tree-section", self.html())
        self.trees[0]["status"] = "not_applicable"
        self.assertNotIn("tree-section", self.html())

    def test_registered_graphs(self):
        registry = registry_for(self.data)
        for key, tree in registry["trees"].items():
            if "start" not in tree:
                continue
            self.assertEqual(len(tree["nodes"]), tree["budget"])
            self.data["mechanics"] = [key]
            self.trees[:] = [dict(self.trees[0], treeId=key, mechanicId=tree["mechanicId"],
                                  kind=tree["kind"], selections=[
                                      dict(nodeId=n["id"], rank=1, factId="f2") for n in tree["nodes"]])]
            validate(self.data)
        self.trees[:] = read_json(ROOT / "fixtures/atlas.json")["modules"]["trees"][:1]
        self.trees[0]["selections"] = [dict(nodeId="46509", rank=1, factId="f2")]
        with self.assertRaisesRegex(ContractError, "disconnected_selection"):
            validate(self.data)

    def test_alternatives(self):
        self.trees.append(dict(self.trees[0], id="alternative"))
        with self.assertRaisesRegex(ContractError, "missing_activity_condition"):
            validate(self.data)
        for i in (0, -1):
            self.trees[i].update(activity={"zh-CN": "刷图", "zh-TW": "刷圖"},
                                 condition={"zh-CN": f"条件{i}", "zh-TW": f"條件{i}"})
        self.assertIn("刷图 · 条件-1", self.html())
