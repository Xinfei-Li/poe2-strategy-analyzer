import unittest

from playwright.sync_api import sync_playwright

from analyzer.contract import ROOT, read_json, validate
from analyzer.public import public_strategy
from analyzer.render import get_locales, layout, protect_ranges, render_html


class TypographyTests(unittest.TestCase):
    def test_modifier_stays_with_number(self):
        for verb in ("提高", "降低", "增加", "减少", "減少"):
            for suffix in (" 15%", "100%", " +1.5%", "2 次", " 10% 至 20%"):
                phrase = verb + suffix
                with self.subTest(phrase=phrase):
                    self.assertEqual(protect_ranges("数量" + phrase + "。"),
                                     f'数量<span class="num-range">{phrase}</span>。')

    def test_localized_layout(self):
        data = public_strategy(validate(read_json(ROOT / "fixtures/atlas.json")))
        with sync_playwright() as worker:
            browser = worker.chromium.launch()
            page = browser.new_page(offline=True, viewport={"width": 1080, "height": 720})
            for locale, count in (("zh-CN", "1 块 · 稀有"), ("zh-TW", "1 塊 · 稀有")):
                with self.subTest(locale=locale):
                    words = get_locales()[locale]
                    page.set_content(render_html(data, "standard-full", locale, words))
                    page.evaluate("document.fonts.ready")
                    layout(page, 1080, words, prepare=True)
                    self.assertEqual(page.locator(".tablet-title p").first.inner_text(), count)
                    self.assertLessEqual(page.locator(".panel.base").bounding_box()["height"], 60)
                    bars = page.locator(".reminder.note,.reminder.avoid").evaluate_all(
                        "els => els.map(n => getComputedStyle(n).borderLeftColor)")
                    self.assertGreaterEqual(len(bars), 2)
                    self.assertEqual(set(bars), {"rgb(221, 191, 136)"})
                    if locale == "zh-TW":
                        self.assertIn("領主界域", page.locator(".atlas .node-key").inner_text())
                        self.assertIn("階級 15 換界石", page.locator(".brief").inner_text())
            browser.close()
