from copy import deepcopy
from contextlib import redirect_stderr
from io import StringIO
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from analyzer.contract import ContractError, ROOT, read_json, registry_for, validate
from analyzer.offline import main
from analyzer.public import public_strategy
from analyzer.render import get_locales, render_html, TEMPLATES


DEMO_VIDEO = "BV" + "0" * 10


class AtlasTests(unittest.TestCase):
    def setUp(self):
        self.data = read_json(ROOT / "fixtures/atlas.json")
        self.trees = self.data["modules"]["trees"]

    def html(self, locale="zh-CN"):
        return render_html(public_strategy(validate(self.data)), "standard-full",
                           locale, get_locales()[locale])

    def test_income_metric_badges(self):
        fact = next(x for x in self.data["facts"] if x["id"] == "example-divine")
        fact.update(amount=25, amountMax=30)
        for provenance in ("ai_inferred", "not_provided", "conflicting"):
            fact["provenance"] = provenance
            for locale in ("zh-CN", "zh-TW"):
                with self.subTest(locale=locale, provenance=provenance):
                    card = self.html(locale).split('<div class="metric">')[1].split("</strong>", 1)
                    self.assertIn("25–30", card[0])
                    tag = get_locales()[locale][provenance]
                    self.assertIn(f'<span class="tag {provenance}">{tag}</span>', card[1].split("</div>")[0])
                    self.assertNotIn(fact["text"][locale], card[0])

    def test_text_only_income_metric(self):
        fact = next(x for x in self.data["facts"] if x["id"] == "example-divine")
        fact.pop("amountMax", None)
        del fact["amount"], fact["currency"]
        fact.update(provenance="not_provided", text={"zh-CN": "未统计单轮净收益", "zh-TW": "未統計單輪淨收益"})
        for locale in ("zh-CN", "zh-TW"):
            with self.subTest(locale=locale):
                card = self.html(locale).split('<div class="metric">')[1]
                self.assertIn(fact["text"][locale], card)
                self.assertIn('class="tag not_provided"', card)
                self.assertNotIn('class="money"', card)

    def test_guide_range_and_header(self):
        fact = next(x for x in self.data["facts"] if x["id"] == "example-divine")
        fact.update(amount=25, amountMax=30)
        self.data["guide"]["profile"] = {
            k: {"zh-CN": v, "zh-TW": v}
            for k, v in zip(("activity", "difficulty", "investment"), ("示例", "中", "低"))
        }
        html = self.html()
        self.assertIn('<span class="num-range">25–30</span>', html)
        self.assertNotIn("推断", html.split("</header>")[0])
        self.assertNotIn("推斷", self.html("zh-TW").split("</header>")[0])
        self.assertNotIn('class="selection-count"', html)
        self.assertLessEqual(html.count("亮框"), 1)
        fact["amountMax"] = 20
        with self.assertRaises(ContractError):
            validate(self.data)

    def test_author_update_before_sections(self):
        label = {"zh-CN": "作者更正", "zh-TW": "作者更正"}
        self.data["guide"]["authorUpdate"] = dict.fromkeys(
            ("notice", "date", "headline", "detail", "replaced", "quote"), label)
        html = self.html()
        self.assertLess(html.index('<aside class="update">'), html.index("<section"))
        self.assertIn(".update h2::before{content:none}", html)

    def hourly_fact(self):
        label = {"zh-CN": "未扣成本", "zh-TW": "未扣成本"}
        fact = next(x for x in self.data["facts"] if x["id"] == "example-divine")
        fact.pop("amountMax", None)
        fact.update(amount=25, provenance="source_confirmed")
        self.data["guide"]["hourly"] = dict(scope=label, note=label, factId=fact["id"])
        return fact

    def test_hourly_requires_author_source(self):
        fact = self.hourly_fact()
        for provenance in ("ai_inferred", "conflicting", "not_provided", "default_recommendation"):
            fact["provenance"] = provenance
            with self.subTest(provenance=provenance), self.assertRaisesRegex(ContractError, "invalid_hourly_source"):
                self.html()

    def test_hourly_currency_once_without_icons(self):
        fact = self.hourly_fact()
        for provenance in ("source_confirmed", "author_supplement"):
            fact["provenance"] = provenance
            for locale in ("zh-CN", "zh-TW"):
                card = self.html(locale).split('<div class="hourly">')[1].split("<small>")[0]
                self.assertEqual(card.count(get_locales()[locale][fact["currency"]]), 1)

    def test_hourly_floor_excludes_range_and_scenario(self):
        fact = self.hourly_fact()
        hourly = self.data["guide"]["hourly"]
        hourly["floor"] = True
        self.assertIn("≥", self.html())
        fact["amountMax"] = 30
        with self.assertRaisesRegex(ContractError, "invalid_hourly_floor"):
            validate(self.data)
        del hourly["factId"]
        hourly["scenario"] = dict(minutes=6, unitsPerMap=1, priceMin=2.5, priceMax=3.5, currency="divine")
        with self.assertRaisesRegex(ContractError, "invalid_hourly_floor"):
            validate(self.data)

    def test_long_loot_label_gap(self):
        fact = next(x for x in self.data["facts"] if x["id"] == "loot")
        fact["label"]["zh-TW"] = "範例六字標籤"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1080, "height": 720})
            page.set_content(self.html("zh-TW"))
            page.evaluate("document.fonts.ready")
            key = page.locator(".economy .line>.key", has_text="範例六字標籤")
            gap = key.evaluate("e => e.nextElementSibling.getBoundingClientRect().left - e.getBoundingClientRect().right")
            self.assertGreaterEqual(gap, 24)
            browser.close()

    def test_hourly_scenario(self):
        label = {"zh-CN": "仅示例", "zh-TW": "僅範例"}
        scenario = dict(minutes=6, unitsPerMap=1, priceMin=2.5, priceMax=3.5, currency="divine")
        self.data["guide"]["hourly"] = dict(scope=label, note=label, scenario=scenario)
        self.assertIn("25–35", self.html())
        scenario["minutes"] = 10
        self.assertIn("15–21", self.html("zh-TW"))
        scenario["priceMax"] = 1
        with self.assertRaises(ContractError):
            self.html()

    def test_hourly_income_copy(self):
        data = public_strategy(validate(self.data))
        stat = next(i for i in data["income"] if i.get("group") == "stat")
        stat["label"] = {"zh-CN": "作者时薪下限", "zh-TW": "作者時薪下限"}
        data["guide"]["summary"] = {"zh-CN": "时薪估算", "zh-TW": "時薪估算"}
        before = deepcopy(data)
        for loc, term in (("zh-CN", "每小时收益"), ("zh-TW", "每小時收益")):
            html = render_html(data, "standard-full", loc, get_locales()[loc])
            self.assertNotRegex(html, "[时時]薪")
            self.assertIn(">作者自述" + term + "下限<", html)
            self.assertIn(term + "估算", html)
        self.assertEqual(before, data)

    def test_hourly_income_preserves_source_and_quotes(self):
        data = public_strategy(validate(self.data))
        for loc, original, replacement in (("zh-CN", "时薪", "每小时收益"),
                                           ("zh-TW", "時薪", "每小時收益")):
            with self.subTest(locale=loc):
                data["title"] = {loc: original + "攻略"}
                data["sourceLabel"] = {loc: original + "原片"}
                data["author"] = original + "玩家"
                data["guide"]["summary"] = {loc: original + "估算，原话「" + original + "」"}
                stat = next(i for i in data["income"] if i.get("group") == "stat")
                stat["text"] = {loc: original + "原文"}
                html = render_html(data, "standard-full", loc, get_locales()[loc])
                self.assertNotIn(original + "原文", html)
                for text in ("攻略", "原片", "玩家"):
                    self.assertIn(original + text, html)
                self.assertIn(replacement + "估算，原话「" + original + "」", html)
                data["sourceLabel"] = {loc: DEMO_VIDEO}
                html = render_html(data, "standard-full", loc, get_locales()[loc])
                self.assertIn(original + f"玩家 · {DEMO_VIDEO}", html)

    def test_missing_atlas_omits_empty_chart_legend(self):
        self.trees[0].update(status="not_provided", selections=[], factIds=[],
                             treeId=None, version=None)
        self.trees[:] = self.trees[:1]
        for locale in ("zh-CN", "zh-TW"):
            messages = get_locales()[locale]
            html = self.html(locale)
            self.assertNotIn(messages["importance"], html)
            self.assertNotIn('<h3 class="subheading">' + messages["atlas"] + '</h3>', html)
            self.assertIn(messages["missing_atlas"], html)

    def test_chapter_hierarchy_and_rendered_fonts(self):
        self.trees[0]["partial"] = True
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1080, "height": 720})
            session = page.context.new_cdp_session(page)
            session.send("DOM.enable")
            session.send("CSS.enable")
            for locale in ("zh-CN", "zh-TW"):
                page.set_content(self.html(locale))
                page.evaluate("document.fonts.ready")
                dots = page.evaluate("""() => {
                    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                    const widths = [];
                    for (let n; (n = walker.nextNode());) {
                        for (const {index: i} of n.data.matchAll(/[·・]/g)) {
                            if (n.data.slice(i-1,i+2) !== " · ") return [];
                            const r = document.createRange();
                            r.setStart(n, i);
                            r.setEnd(n, i+1);
                            widths.push(r.getBoundingClientRect().width / parseFloat(getComputedStyle(n.parentElement).fontSize));
                        }
                    }
                    return widths;
                }""")
                self.assertGreaterEqual(len(dots), 3)
                self.assertTrue(all(0.15 < w < 0.5 for w in dots), dots)
                self.assertTrue(page.locator(".rate-notes, .rate-notes small").evaluate_all(
                    "els => els.length === 2 && els.every(el => getComputedStyle(el).textAlign === 'left')"))
                self.assertEqual(page.locator("section h2").count(), page.locator("h2 > .emblem").count())
                self.assertEqual(page.locator("h3 .emblem, .tablet-title .emblem").count(), 0)
                self.assertTrue(page.locator(".node-mark").evaluate_all("""marks => marks.length > 0 &&
                    marks.every(mark => {
                        const digit = mark.querySelector('text');
                        const row = mark.closest('.node-key li');
                        const box = mark.getBoundingClientRect();
                        const title = mark.nextElementSibling.getBoundingClientRect();
                        const dim = document.querySelector('.atlas-map .atlas-dot:not(.lit) circle');
                        return row && mark.parentElement.matches('.key') && mark.matches('svg.atlas-dot:not(.lit)') &&
                            getComputedStyle(mark.querySelector('circle')).stroke === getComputedStyle(mark.nextElementSibling).color &&
                            (!digit || (digit.getAttribute('text-anchor') === 'middle' &&
                                        digit.getAttribute('dominant-baseline') === 'central')) &&
                            mark.nextElementSibling.matches('.node-name') &&
                            Math.abs(box.y + box.height / 2 - title.y -
                                parseFloat(getComputedStyle(mark.nextElementSibling).lineHeight) / 2) < 1;
                    })"""))
                self.assertTrue(page.locator(".atlas .node-key .val").evaluate_all("""notes =>
                    notes.length > 0 && notes.every(note => {
                        const label = note.parentElement.querySelector('.key').getBoundingClientRect();
                        const body = note.getBoundingClientRect();
                        return Math.abs(body.top - label.bottom - 4) < 1 &&
                            Math.abs(body.left - label.left) < 1 && Math.abs(body.right - label.right) < 1;
                    })"""))
                self.assertTrue(page.locator(".atlas .atlas-chart").evaluate_all("""charts =>
                    charts.length > 0 && charts.every(chart => {
                        const tree = chart.querySelector('.atlas-map');
                        const start = tree.querySelector('.atlas-dot path');
                        const first = chart.querySelector('.node-key .key');
                        const dim = tree.querySelector('.atlas-dot:not(.lit) circle');
                        return Math.abs(tree.getBoundingClientRect().top - first.getBoundingClientRect().top) < 1 &&
                            getComputedStyle(start).fill === getComputedStyle(dim).stroke;
                    })"""))
                root = session.send("DOM.getDocument")["root"]["nodeId"]
                expected = "NotoSansSC-Regular" if locale == "zh-CN" else "NotoSansTC-Regular"
                for selector in (".node-name", ".line .key", ".line .val"):
                    node = session.send("DOM.querySelector", {"nodeId": root, "selector": selector})["nodeId"]
                    fonts = session.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
                    self.assertIn(expected, [font["postScriptName"] for font in fonts if font["isCustomFont"]])
                for selector in ("h1", ".rune-board .lit", ".rate-notes", ".metric .money"):
                    self.assertIn("Guide Sans", page.locator(selector).first.evaluate(
                        "el => getComputedStyle(el).fontFamily"))
                nodes = session.send("DOM.querySelectorAll", {"nodeId": root, "selector": "h1,h2"})["nodeIds"]
                self.assertTrue(nodes)
                for node in nodes:
                    fonts = session.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
                    self.assertTrue(fonts)
                    for font in fonts:
                        self.assertNotRegex(font["postScriptName"], r"(?i)simsun|mingliu|songti|notoserif")
                        if font["familyName"] in ("Microsoft YaHei", "Microsoft JhengHei"):
                            self.assertIn("Bold", font["postScriptName"])
                self.assertTrue(page.locator("h1,h2").evaluate_all(
                    "els => els.every(e => getComputedStyle(e).fontWeight === '700')"))
            browser.close()

    def test_video_credit(self):
        attribution = self.data["attribution"]
        attribution.update(author="测试作者", sourceUrl=f"https://www.bilibili.com/video/{DEMO_VIDEO}?private=1")
        for label in (None, {"zh-CN": f"视频 {DEMO_VIDEO}", "zh-TW": f"影片 {DEMO_VIDEO}"}):
            if label:
                attribution.update(sourceLabel=label, sourceUrl=None)
            for locale in ("zh-CN", "zh-TW"):
                html = self.html(locale)
                self.assertIn(f">测试作者 · {DEMO_VIDEO}</span>", html)
                self.assertNotIn("private=1", html)

    def test_video_credit_matches_chip_size(self):
        self.data["attribution"].update(author="abc作者", sourceUrl=f"https://www.bilibili.com/video/{DEMO_VIDEO}")
        with sync_playwright() as worker:
            browser = worker.chromium.launch()
            page = browser.new_page(viewport={"width": 1080, "height": 720})
            for locale, prefix in (("zh-CN", "视频"), ("zh-TW", "影片")):
                page.set_content(self.html(locale))
                chips = page.locator(".chips .chip")
                size = "node => getComputedStyle(node).fontSize"
                self.assertEqual(chips.first.evaluate(size), page.locator(".video-credit span").evaluate(size))
            browser.close()

    def test_video_missing_author(self):
        attribution = self.data["attribution"]
        attribution.update(sourceUrl=f"https://www.bilibili.com/video/{DEMO_VIDEO}")
        attribution.pop("author")
        for value in (None, "", "  ", "Bilibili"):
            if value is not None:
                attribution["author"] = value
            errors = StringIO()
            with patch("analyzer.offline.read_json", return_value=self.data), redirect_stderr(errors):
                self.assertEqual(main(["validate", "example.json"]), 0)
            self.assertIn("WARNING: 视频来源缺少作者名", errors.getvalue())
            self.assertIn(f">{DEMO_VIDEO}</span>", self.html())
        attribution.update(sourceUrl=None, author="")
        with self.assertRaises(ContractError):
            validate(self.data)

    def test_partial_observations(self):
        self.data.pop("demoRealms")
        self.data.update(demo=False, projectTranslationLocales=["zh-CN"])
        self.data["game"]["realm"] = "unconfirmed"
        self.data["attribution"]["sourceLabel"] = {"zh-CN": "示例来源", "zh-TW": "範例來源"}
        self.trees[0].update(partial=True, factIds=["f2", "f4"],
                             selections=[dict(nodeId="46509", rank=1, factId="f2")])
        self.trees[:] = self.trees[:1]
        self.data["mechanics"] = []
        html = self.html()
        self.assertNotIn("项目译文", html)
        self.assertIn("示例来源", html)
        self.assertNotIn("專案譯文", self.html("zh-TW"))
        self.assertIn("总点数未知", html)
        self.assertIn("万古激化", html)
        self.assertNotIn("敕令余波", html)
        self.assertEqual(html.count('class="atlas-dot lit"'), 1)
        self.assertNotIn('class="lit"/>', html)
        self.trees[0].pop("partial")
        with self.assertRaisesRegex(ContractError, "disconnected_selection"):
            validate(self.data)

    def test_observations_follow_legend_order(self):
        self.trees[0]["partial"] = True
        self.trees[0]["selections"][0].update(factId="f1", important=True)
        self.trees[0]["factIds"].append("f1")
        tree = public_strategy(validate(self.data))["trees"][0]
        index = [p["id"] for p in tree["diagram"]["legend"]].index("10745")
        self.assertEqual(tree["diagram"]["legend"][index]["note"]["text"], self.data["facts"][0]["text"])

    def test_guide_sections_currency_and_privacy(self):
        self.data["modules"]["boss"].update(status="provided", factIds=["f4"])
        html = self.html()
        self.assertEqual(html.count("先清路口"), 1)
        self.assertNotIn("服别", html)
        self.assertIn("1.0.0a · 合成赛季", html)
        self.assertLess(html.index("赛季节点"), html.index("大师天赋"))
        self.assertLess(html.index("大师天赋"), html.index("石板配置"))
        self.assertNotIn("项目译文", html)
        for value in ("额外保险箱", "词缀筛选", "基础属性", "惊喜掉落", "作者展示的战利品",
                      "投入 低", "亮框为重要节点", "整理制作"):
            self.assertIn(value, html)
        self.assertEqual(html.count('class="metric"'), 3)
        self.assertEqual(html.count('class="alert"'), 1)
        for name in ("神圣石", "混沌石", "崇高石"):
            self.assertIn(name, html)

    def test_tablet_missing_rows_keep_required_only(self):
        card = self.data["guide"]["tablets"][0]
        for key in ("required", "optional", "avoid", "unused"):
            del card[key]
        card["recommended"] = {"zh-CN": "未提供", "zh-TW": "未知"}
        for locale in ("zh-CN", "zh-TW"):
            words = get_locales()[locale]
            panel = self.html(locale).split('class="panel tablet"', 1)[1].split("</section>", 1)[0]
            self.assertEqual(panel.count('class="line"'), 2)
            self.assertIn(words["required"], panel)
            self.assertIn(words["alternative"], panel)
            self.assertEqual(panel.count(words["not_provided"]), 1)
            for key in ("recommended", "optional", "avoid", "unused", "observed"):
                self.assertNotIn(words[key], panel)

    def test_key_value_rows_drop_placeholders_without_losing_explanations(self):
        rows = {fact["id"]: fact for fact in self.data["facts"]}
        rows["filter"]["text"] = {"zh-CN": "未提供", "zh-TW": "未知"}
        rows["loot"]["text"] = {"zh-CN": "未知", "zh-TW": "未提供"}
        rows["map"].update(provenance="not_provided")
        html = self.html()
        self.assertNotIn("词缀筛选", html)
        self.assertNotIn("作者展示的战利品", html)
        self.assertIn("15 阶", html)
        rows["filter"]["label"] = {"zh-CN": "必选词缀", "zh-TW": "必選詞綴"}
        self.assertIn("词缀筛选", self.html())
        self.assertRegex(self.html("zh-TW"), r'必選詞綴</span>\s*<span class="val">未提供')

    def test_skip_empty_season_and_keep_stacked_masters(self):
        self.trees[:] = [tree for tree in self.trees if tree["kind"] != "mechanic"]
        html = self.html()
        self.assertNotIn("赛季节点", html)
        self.assertEqual(html.count('class="rune-board"'), 2)
        self.assertLess(html.index("地图天赋"), html.index("大师天赋"))

    def test_choice_and_visibility(self):
        self.trees[0]["selections"][0].update(choice=6, important=False)
        tree = public_strategy(validate(self.data))["trees"][0]
        point = next(n for n in tree["diagram"]["points"] if n["id"] == "10745")
        self.assertEqual(point["number"], 6)
        self.assertFalse(point["important"])
        self.assertNotIn("敕令余波", self.html())

    def test_selected_non_choice_is_a_dot(self):
        self.trees[0]["selections"][0]["important"] = True
        self.trees[0]["selections"][1]["choice"] = 2
        tree = public_strategy(validate(self.data))["trees"][0]
        point = next(n for n in tree["diagram"]["points"] if n["id"] == "10745")
        self.assertTrue(point["selected"])
        self.assertNotIn("number", point)
        self.assertIn('<span class="node-name">敕令余波</span>', self.html())

    def test_unverified_league_is_omitted_by_locale(self):
        self.data["patchLabel"] = "1.0.0c"
        self.data.pop("leagueLabel", None)
        for locale in ("zh-CN", "zh-TW"):
            self.assertIn('版本 1.0.0c</span>', self.html(locale))
        self.data["leagueLabel"] = {"zh-CN": "示例赛季"}
        self.assertIn('版本 1.0.0c · 示例赛季</span>', self.html())
        self.assertIn('版本 1.0.0c</span>', self.html("zh-TW"))

    def test_master_missing_translation_marks_pending(self):
        registry = deepcopy(registry_for(self.data))
        nodes = registry["trees"]["hilda"]["nodes"]
        with patch("analyzer.public.registry_for", return_value=registry):
            for node, css in zip(nodes[:2], ("lit", "dim")):
                del node["label"]["zh-TW"]
                self.assertIn(f'<span class="{css}">待核實</span>',
                              self.html("zh-TW"))
                self.assertIn(f'<span class="{css}">{node["label"]["zh-CN"]}</span>',
                              self.html("zh-CN"))

    def test_master_slots_follow_in_game_panels(self):
        # ??????????????????????
        rows = {
            "jado": ((3, 2, 1), (5, 6, 4), (7, 9, 8), (12, 10, 11)),
            "doryani": ((3, 1, 2), (5, 4, 6), (8, 9, 7), (12, 10, 11)),
            "hilda": ((1, 2, 3), (5, 4, 6), (9, 7, 8), (11, 12, 10)),
        }
        for master, panel in rows.items():
            with self.subTest(master=master):
                expected = [f"{master.title()}Keystone{n}" for row in panel for n in row]
                self.assertEqual(registry_for(self.data)["trees"][master]["slotOrder"], expected)

    def test_partial_grid_uses_localized_registry_order(self):
        panel = self.trees[-1]
        panel.update(observedSlots=[1, 8], slotNodeIds=["HildaKeystone1", "HildaKeystone7"])
        for loc in ("zh-CN", "zh-TW"):
            html = self.html(loc).split('class="rune-board"')[-1].split("</div>")[0]
            self.assertEqual(html.count('<span class="lit">'), 2)
            self.assertEqual(html.count('<span class="dim">'), 10)
            self.assertNotIn(get_locales()[loc]["pending_node"], html)
            self.assertNotIn('"></span>', html)
            self.assertIn("远古铭文" if loc == "zh-CN" else "遠古銘文", html)

    def test_grid_observation(self):
        panel = self.trees[-1]
        panel["observedSlots"] = [2, 8]
        for locale in ("zh-CN", "zh-TW"):
            html = self.html(locale)
            pending = get_locales()[locale]["pending_node"]
            self.assertEqual(html.count(f'<span class="lit">{pending}</span>'), 2)
            self.assertNotIn('<span class="dim"></span>', html)
        panel["slotNodeIds"] = [x["nodeId"] for x in reversed(panel["selections"])]
        self.assertNotIn('<span class="lit">第 ', self.html())
        self.assertNotIn('<span class="lit"></span>', self.html())
        panel["inactiveSlots"] = {"1": "HildaKeystone2"}
        for locale in ("zh-CN", "zh-TW"):
            slots = public_strategy(validate(self.data))["trees"][-1]["diagram"]["slots"]
            name = slots[0]["label"][locale]
            self.assertIn(f'<span class="dim">{name}</span>', self.html(locale))
            self.assertNotIn('<span class="dim"></span>', self.html(locale))
        for invalid in ({"2": "HildaKeystone2"}, {"13": "HildaKeystone2"},
                        {"1": "HildaKeystone1"}, {"1": "invalid"},
                        {"1": "HildaKeystone2", "3": "HildaKeystone2"}):
            panel["inactiveSlots"] = invalid
            with self.assertRaises(ContractError):
                validate(self.data)
        del panel["inactiveSlots"]
        panel["slotNodeIds"] = ["invalid"]
        with self.assertRaises(ContractError):
            validate(self.data)
        del panel["slotNodeIds"]
        for invalid in ([1], [1, 13], [2, 2]):
            panel["observedSlots"] = invalid
            with self.assertRaises(ContractError):
                validate(self.data)

    def test_currency_icons_and_names(self):
        for locale in ("zh-CN", "zh-TW"):
            for currency in ("divine", "chaos", "exalted"):
                data = public_strategy(validate(self.data))
                data["_icons"] = {currency: "demo-icon"}
                row = next(x for x in data["income"] if x.get("group") == "stat")
                row.pop("amountMax", None)
                row.update(currency=currency, amount=33, text={locale: "單價"})
                html = render_html(data, "standard-full", locale, get_locales()[locale])
                label = get_locales()[locale][currency]
                self.assertIn(f'<strong class="money">33 <img src="demo-icon" alt="{label}"></strong>', html)
                self.assertNotIn(f"單價 · {label}", html)

    def test_reader_labels(self):
        for locale in ("zh-CN", "zh-TW"):
            data = public_strategy(validate(self.data))
            data["_icons"] = {"divine": "demo"}
            row = next(x for x in data["income"] if x.get("group") == "stat")
            row.update(currency="divine", text={locale: "<b>6–7 次"})
            html = render_html(data, "standard-full", locale, get_locales()[locale])
            self.assertNotIn('&lt;b&gt;<span class="num-range">6–7 次</span> · ' + get_locales()[locale]["divine"], html)
            self.assertNotIn('class="tag source_confirmed"', html)
            self.assertNotIn('class="tag confirmed"', html)
            self.assertNotIn('class="tag default"', html)
            self.assertIn("墨客 Mok3 · 整理製作" if locale == "zh-TW" else "墨客 Mok3 · 整理制作", html)

    def test_subheadings_and_separate_tree_note(self):
        self.trees[0]["partial"] = True
        self.data["facts"].append(dict(id="missing", provenance="not_provided", confidence=None,
                                       evidenceIds=[], text={"zh-CN": "子树未展示", "zh-TW": "子樹未展示"}))
        self.trees[0]["factIds"].append("missing")
        html = self.html()
        self.assertIn('子树未展示</aside>', html)
        self.assertEqual(html.count("子树未展示"), 1)
        for title in ("基础属性", "词缀筛选", "作者展示的战利品", "惊喜掉落"):
            self.assertIn(">" + title + "</h3>", html)
        self.assertEqual(html.count('<span class="serial">01</span>'), 1)
        for kind in ("atlas", "season", "master", "loot", "waystone", "tablet", "build", "highlights"):
            self.assertIn(f'data-emblem="{kind}"', html)

    def test_badge_fallback(self):
        from analyzer.render import ENV
        badge = ENV.get_template("badges.html").module.badge
        from analyzer.render import badge_uri
        self.assertIn(badge_uri("generic"), badge("new-module"))
        self.assertNotIn(badge_uri("generic"), badge("master"))

    def test_adjacent_filter_labels(self):
        row = next(f for f in self.data["facts"] if f["id"] == "filter")
        row["label"] = {"zh-CN": "必选词缀", "zh-TW": "必選詞綴"}
        extra = dict(row, id="more", text={"zh-CN": "另一条", "zh-TW": "另一條"})
        self.data["facts"].append(extra)
        self.data["modules"]["maps"]["factIds"].append("more")
        for locale, suffix in (("zh-CN", "，另一条"), ("zh-TW", "，另一條")):
            html = self.html(locale)
            visible = html.replace('<span class="num-range">', '').replace('</span>', '')
            self.assertIn(row["text"][locale] + suffix, visible)

    def test_tablet_charges(self):
        self.data["guide"]["tablets"][0]["observed"] = {"zh-CN": "增加 2 次，余 4 次", "zh-TW": "剩 3 次"}
        self.assertIn("增加 2 次", self.html())
        self.assertNotIn("余 4 次", self.html())
        self.assertNotIn("剩 3 次", self.html("zh-TW"))

    def test_review_footer(self):
        from analyzer.review import decide, digest
        del self.data["review"]
        def signatures():
            result = []
            for loc, label in (("zh-CN", "人工审核"), ("zh-TW", "人工審核")):
                footer = self.html(loc).split('<div class="signature">', 1)[1]
                self.assertIn(f"<strong>AI 整理 · {label}</strong>", footer)
                self.assertIn(get_locales()[loc]["generated"], footer)
                self.assertNotIn(get_locales()[loc]["reviewed_at"], footer)
                result.append(footer)
            return result

        original = signatures()
        self.data = decide(self.data, digest(self.data), "Reviewer", "approved")
        self.assertEqual(original, signatures())
        self.data["title"]["zh-CN"] += "修订"
        self.assertEqual(original, signatures())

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
        for term in ("缝合血肉", "隐秘之流", "精华探源", "撕开裂隙"):
            self.assertIn(term, html)
        self.assertNotIn('<span class="node-name">草原行家</span>', html)
        self.assertIn('<span class="dim">陈年腐化</span>', html)
        self.assertIn('<span class="lit">缝合血肉</span>', html)
        self.assertIn("血肉縫補", self.html("zh-TW"))

    def test_demo_realms_and_date(self):
        for locale, realm in (("zh-CN", "国服"), ("zh-TW", "台服")):
            html = self.html(locale)
            self.assertNotIn(f"<strong>{realm}</strong>", html)
            self.assertIn("2026/12/23", html)
        self.data["demo"] = False
        with self.assertRaisesRegex(ContractError, "synthetic_only"):
            validate(self.data)
        self.data.pop("demoRealms")
        self.assertNotIn("陸服", self.html("zh-TW"))

    def test_demo_displays_choices_instead_of_position_numbers(self):
        for tree in public_strategy(validate(self.data))["trees"][:2]:
            source = next(t for t in self.trees if t["kind"] == tree["kind"])
            expected = {s["nodeId"]: s["choice"] for s in source["selections"] if "choice" in s}
            graph = tree["diagram"]
            self.assertEqual(set(expected), {p["id"] for p in graph["points"] if p.get("major")})
            self.assertEqual(len(expected), 30 if tree["kind"] == "atlas" else 4)
            self.assertEqual({p["id"]: p["number"] for p in graph["points"] if "number" in p}, expected)
            important = [p for p in graph["legend"] if p["important"]]
            self.assertEqual({p["id"] for p in important},
                             {s["nodeId"] for s in source["selections"] if s["important"]})
            self.assertEqual(len(important), 4 if tree["kind"] == "atlas" else 3)
            for loc in ("zh-CN", "zh-TW"):
                notes = {p["note"]["text"][loc] for p in important}
                self.assertEqual(len(notes), len(important))
                self.assertTrue(all(any(c.isdigit() for c in note) for note in notes))
        for locale in ("zh-CN", "zh-TW"):
            notes = self.html(locale).split('class="rate-notes">')[1].split("</div>")[0]
            self.assertNotIn("·", notes)
            self.assertIn("。", notes)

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

    def test_unavailable_master_rules_return_cli_errors(self):
        registry = registry_for(self.data)
        self.assertEqual(registry["masterLimit"], 4)
        self.data["modules"]["master"].update(status="provided")
        for masters, limit, code in [
            ({}, 4, "master_options_unavailable"),
            ({"one": {}}, None, "master_limit_unavailable"),
            ({"one": {}}, "missing", "master_limit_unavailable"),
        ]:
            rules = dict(registry, masters=masters, masterLimit=limit)
            if limit == "missing":
                del rules["masterLimit"]
            err = StringIO()
            with (
                self.subTest(code=code, limit=limit),
                redirect_stderr(err),
                patch("analyzer.offline.read_json", return_value=self.data),
                patch("analyzer.contract.registry_for", return_value=rules),
            ):
                self.assertEqual(main(["validate", "example.json"]), 1)
                self.assertEqual(err.getvalue().strip(), f"ERROR: modules.master: {code}")

    def test_empty_provided_atlas_is_unknown(self):
        self.trees[:] = self.trees[:1]
        self.data["mechanics"] = []
        self.trees[0]["selections"] = []
        tree, = public_strategy(validate(self.data))["trees"]
        self.assertEqual(tree["status"], "not_provided")
        for locale in ("zh-CN", "zh-TW"):
            html = self.html(locale)
            self.assertNotIn(tree["mechanic"][locale], html)
            self.assertIn(get_locales()[locale]["missing_atlas"], html)
            self.assertNotIn('class="atlas-map"', html)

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
