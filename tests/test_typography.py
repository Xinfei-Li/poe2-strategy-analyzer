import unittest

from playwright.sync_api import sync_playwright

from analyzer.contract import ROOT, read_json, validate
from analyzer.public import public_strategy
from analyzer.render import get_locales, layout, protect_ranges, render_html


def rendered_lines(note):
    return note.evaluate("""el => {
        const range = document.createRange();
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        const lines = new Map();
        for (let n; (n = walker.nextNode());) {
            for (let i=0; i<n.length; i++) {
                range.setStart(n,i);
                range.setEnd(n,i+1);
                const y = range.getBoundingClientRect().top;
                lines.set(y, (lines.get(y) || '') + n.data[i]);
            }
        }
        return [...lines.values()].map(s => s.trim()).filter(Boolean);
    }""")


class TypographyTests(unittest.TestCase):
    def test_modifier_stays_with_number(self):
        for verb in ("提高", "降低", "增加", "减少", "減少"):
            for suffix in (" 15%", "100%", " +1.5%", "2 次", " 10% 至 20%"):
                phrase = verb + suffix
                with self.subTest(phrase=phrase):
                    self.assertEqual(protect_ranges("数量" + phrase + "。"),
                                     f'数量<span class="num-range">{phrase}</span>。')

    def test_node_wrapping_falls_back_to_word_boundaries(self):
        # No punctuation or clause break is available in this narrow note.
        data = public_strategy(validate(read_json(ROOT / "fixtures/atlas.json")))
        words = get_locales()["zh-CN"]
        with sync_playwright() as worker:
            browser = worker.chromium.launch()
            page = browser.new_page(offline=True, viewport={"width": 1080, "height": 720})
            page.set_content(render_html(data, "standard-full", "zh-CN", words))
            page.evaluate("document.fonts.ready")
            note = page.locator(".node-key .val").first
            note.evaluate("el => {el.style.width='7em'; el.textContent='森林道路通往附近城镇'}")
            self.assertEqual(rendered_lines(note), ["森林道路通", "往附近城镇"])
            layout(page, 1080, words, prepare=True)
            self.assertIn(rendered_lines(note), [
                ["森林道路", "通往附近城镇"], ["森林道路通往", "附近城镇"]])
            browser.close()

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
                    note = page.locator(".node-key .val").filter(has_text="150%")
                    lines = rendered_lines(note)
                    self.assertEqual(len(lines), 2)
                    self.assertEqual("".join(lines), note.inner_text().strip())
                    self.assertTrue(lines[0].endswith("的") or lines[1].startswith("和"), lines)
                    term = "身躯精华" if locale == "zh-CN" else "肉體精髓"
                    self.assertEqual(sum(line.count(term) for line in lines), 2, lines)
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
