from copy import deepcopy
import unittest

from playwright.sync_api import sync_playwright

from analyzer.contract import ContractError, ROOT, read_json, validate
from analyzer.public import public_strategy
from analyzer.render import BADGE_KEYS, get_locales, layout, render_html


class FormatTests(unittest.TestCase):
    def test_public_assets(self):
        manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8").splitlines()
        files = read_json(ROOT / "PUBLIC_FILES.json")["files"]
        self.assertEqual(sorted("include " + name for name in files), sorted(manifest))
        for name in files:
            self.assertTrue((ROOT / name).is_file(), name)
        self.assertTrue({f"templates/badges/{key}.svg" for key in BADGE_KEYS} <= set(files))
        for name in ("manifest.json", "strategy.public.json", "standard-full.zh-CN.png",
                     "standard-full.zh-TW.png"):
            self.assertIn(f"docs/examples/{name}", files)

    def test_invalid_blocks(self):
        original = read_json(ROOT / "fixtures/atlas.json")
        cases = [
            ("schema_validation_failed", lambda g: g.pop("tablets")),
            ("quantity exceeds", lambda g: g["tablets"][0].update(quantity=2)),
            ("symbols", lambda g: g["blocks"]["tablets"][0]["symbols"].pop()),
            ("schema_validation_failed", lambda g: g["blocks"]["maps"][0]["cards"].pop()),
            ("remove sequence arrow", lambda g: g["blocks"]["maps"][0]["cards"][0]["title"].update({"zh-TW": "A → B"})),
            ("remove trailing punctuation", lambda g: g["blocks"]["prepare"][0]["cards"][0]["actions"][0].update({"zh-CN": "准备。"})),
            ("schema_validation_failed", lambda g: g["overview"]["flow"][0].pop("zh-TW")),
            ("schema_validation_failed", lambda g: g["blocks"]["prepare"][0]["cards"][0].update(icon="../other")),
            ("schema_validation_failed", lambda g: g["blocks"]["play"][0].update(private="hidden")),
        ]
        for error, damage in cases:
            with self.subTest(error=error):
                data = deepcopy(original)
                damage(data["guide"])
                with self.assertRaisesRegex(ContractError, error):
                    validate(data)

    def test_legacy_and_ring_only(self):
        data = read_json(ROOT / "fixtures/atlas.json")
        for key in ("overview", "blocks", "tabletSlots"):
            del data["guide"][key]
        data["guide"]["summary"] = {"zh-CN": "按顺序走", "zh-TW": "照順序走"}
        tree = data["modules"]["trees"][0]
        choice = next(n for n in tree["selections"] if n["important"])
        choice["ringOnly"] = True
        tree["factIds"].remove(choice["factId"])
        html = render_html(public_strategy(validate(data)), "standard-full", "zh-CN", get_locales()["zh-CN"])
        self.assertIn("按顺序走", html)
        self.assertIn(f'class="atlas-dot lit" data-node="{choice["nodeId"]}"', html)
        self.assertNotIn(f'<li data-node="{choice["nodeId"]}"', html)

    def test_geometry_guards(self):
        data = public_strategy(validate(read_json(ROOT / "fixtures/atlas.json")))
        words = get_locales()["zh-CN"]
        with sync_playwright() as worker:
            browser = worker.chromium.launch()
            page = browser.new_page(offline=True, viewport={"width": 1080, "height": 720})
            page.set_content(render_html(data, "standard-full", "zh-CN", words))
            page.evaluate("document.fonts.ready")
            layout(page, 1080, words, prepare=True)
            self.assertEqual(page.locator(".brief>div").count(), 4)
            self.assertEqual(page.locator(".options .either").count(), 3)
            self.assertEqual(page.locator(".cases .either,.cases .arrow").count(), 0)
            titles = page.locator("main>section h2").all_text_contents()
            self.assertLess(titles.index(words["maps"]), titles.index(words["tablets"]))
            self.assertEqual(titles[-1], words["economy"])
            original = page.locator("main").inner_html()
            for error, change in [
                ("layout_overflow", "get('.actions').style.cssText='height:1px;overflow:hidden'"),
                ("trailing_punctuation", "get('.steps .actions div').textContent='开门，'"),
                ("trailing_punctuation", "get('.steps .actions div').innerHTML='开门。<br>过桥'"),
                ("card_border", "get('.options article').style.border='none'"),
                ("card_alignment", "get('.cases strong').style.translate='0 8px'"),
                ("choice_marker", "get('.either').style.translate='16px'"),
                ("choice_marker", "get('.cases article').append(get('.either').cloneNode(true))"),
                ("choice_title", "get('.options').previousElementSibling.textContent='路线'"),
                ("step_arrow", "get('.options article').append(get('.arrow').cloneNode(true))"),
                ("step_arrow", "get('.vertical .arrow').remove()"),
                ("arrow_spacing", "get('.vertical .arrow').style.translate='0 3px'"),
                ("split_modifier", "get('.node-key .val').innerHTML='怪物的数量提<br>高 15% 时继续'"),
                ("split_modifier", "get('.node-key .val').innerHTML='怪物的數量增<br>加 100% 時繼續'"),
                ("split_modifier", "get('.node-key .val').innerHTML='怪物的數量減少<br>15% 時繼續'"),
                ("short_line", "const el=get('.node-key .val');el.style.cssText='text-wrap:wrap;width:205px';"
                               "el.textContent='清理通道预先留好退路。'"),
                ("short_line", "get('.node-key .val').innerHTML='先確認四周再<br>開裂痕。'"),
                ("leader_text_overlap", "get('.node-key li').style.translate='0 -125px';"
                                        "get('.leaders line').y2.baseVal.value-=125"),
                ("step_alignment", "get('.order').style.left='50%'"),
                ("step_alignment", "get('.steps strong').style.translate='14px'"),
                ("cell_separator", "get('.cells b').remove()"),
                ("tree_leader", "get('.leaders line').style.strokeDasharray='none'"),
                ("tree_geometry", "get('.atlas-map line').remove()"),
                ("tree_geometry", "get('.atlas-map line').setAttribute('x1','123456')"),
                ("master_grid", "get('.rune-board').style.gridTemplateColumns='repeat(4,1fr)'"),
                ("rate_alignment", "get('.amount .money').style.translate='12px'"),
            ]:
                with self.subTest(error=error, change=change):
                    page.evaluate("html=>document.querySelector('main').innerHTML=html", original)
                    page.evaluate("()=>{const get=s=>document.querySelector(s);" + change + "}")
                    with self.assertRaisesRegex(ContractError, error):
                        layout(page, 1080, words)
            browser.close()
