import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from analyzer.contract import ROOT, read_json, validate
from analyzer.public import public_strategy
from analyzer.render import export, LANGUAGES, TEMPLATES


class OfflineReleaseTests(unittest.TestCase):
    def command(self, *args):
        return subprocess.run([sys.executable, "-m", "analyzer", *map(str, args)],
                              capture_output=True, encoding="utf-8")

    def test_public_help_and_removed_commands(self):
        result = self.command("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Offline JSON", result.stdout)
        self.assertIn("example,validate,migrate,export-public,render", result.stdout)
        for command in ("analyze", "capture", "assist", "extract-plan", "job-run", "preview"):
            result = self.command(command)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("invalid choice", result.stderr)

    def test_example_edits_and_no_overwrite(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "mine.json"
            self.assertEqual(self.command("example", "--out", source).returncode, 0)
            raw = json.loads(source.read_text(encoding="utf-8"))
            raw["title"] = {"zh-CN":"我的离线攻略", "zh-TW":"我的離線攻略", "en":"My offline strategy"}
            source.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
            before = source.read_bytes()
            self.assertEqual(self.command("validate", source).returncode, 0)
            self.assertEqual(self.command("example", "--out", source).returncode, 1)
            self.assertEqual(source.read_bytes(), before)

    def test_deep_json_reports_user_error(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "deep.json"
            source.write_text("[" * 100_000 + "0" + "]" * 100_000, encoding="utf-8")
            result = self.command("validate", source)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stderr.strip(), "ERROR: invalid_json")

    def test_source_urls_validate_and_cannot_create_estimates(self):
        from analyzer.contract import ContractError
        from analyzer.economy import estimate
        from copy import deepcopy
        valid = read_json(ROOT / "fixtures/economy-complete.json")
        for url in ("https://example.invalid/price?id=1", "http://example.invalid/price"):
            data = deepcopy(valid)
            data["economy"]["items"][0]["price"]["sourceUrl"] = url
            self.assertIsNotNone(estimate(validate(data)["economy"])["netRegular"])
        for url in ("not a url at all", "file:///local/price", "https://", "https://user:password@example.invalid", "https://example.invalid:bad", "https://example.invalid/%ZZ", "https://example.invalid/<price>", "https://exa|mple.invalid"):
            with self.subTest(url=url), TemporaryDirectory() as tmp:
                data = deepcopy(valid)
                data["economy"]["items"][0]["price"]["sourceUrl"] = url
                with self.assertRaises(ContractError):
                    validate(data)
                self.assertIsNone(estimate(data["economy"])["netRegular"])
                source = Path(tmp) / "invalid-url.json"
                from analyzer.review import strategy_json
                source.write_text(strategy_json(data), encoding="utf-8")
                result = self.command("validate", source)
                self.assertEqual(result.returncode, 1)
                self.assertIn("sourceUrl", result.stderr)
        data = deepcopy(valid)
        data["attribution"]["sourceUrl"] = "not a url"
        with self.assertRaises(ContractError):
            validate(data)

    def test_stale_approval_can_only_render_as_unreviewed(self):
        from analyzer.review import decide, digest, strategy_json
        data = read_json(ROOT / "fixtures/atlas.json")
        signed = decide(data, digest(data), "Reviewer", "approved")
        signed["title"]["zh-CN"] += "修订"
        with TemporaryDirectory() as tmp:
            source, output = Path(tmp) / "input.json", Path(tmp) / "out"
            source.write_text(strategy_json(signed), encoding="utf-8")
            result = self.command("render", source, "--out", output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(read_json(output / "manifest.json")["reviewStatus"], "not_reviewed")
            self.assertNotIn("reviewedAt", read_json(output / "strategy.public.json"))

    def test_optional_icons_stay_out_of_projection(self):
        from base64 import b64decode
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            image = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
            (directory / "divine.png").write_bytes(image)
            output = directory / "images"
            data = public_strategy(validate(read_json(ROOT / "fixtures/atlas.json")))
            self.assertEqual(export(data, output, TEMPLATES, ["zh-CN"], icon_dir=directory), 1)
            self.assertEqual(read_json(output / "manifest.json")["networkRequests"], 0)
            self.assertNotIn("_icons", read_json(output / "strategy.public.json"))

    def test_example_manifest_matches_committed_files(self):
        from hashlib import sha256

        folder = ROOT / "docs/examples"
        manifest = read_json(folder / "manifest.json")
        self.assertEqual(len(manifest["outputs"]), 2)
        for item in [manifest["publicStrategy"], *manifest["outputs"]]:
            self.assertEqual(sha256((folder / item["file"]).read_bytes()).hexdigest(), item["sha256"])

    def test_committed_examples_match_default_render(self):
        examples = ROOT / "docs/examples"
        expected = read_json(examples / "manifest.json")
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "examples"
            result = self.command("render", ROOT / "fixtures/atlas.json", "--out", output)
            self.assertEqual(result.returncode, 0, result.stderr)
            actual = read_json(output / "manifest.json")
            for locale in ("zh-CN", "zh-TW"):
                name = f"standard-full.{locale}.png"
                with self.subTest(locale=locale):
                    self.assertTrue(
                        (output / name).read_bytes() == (examples / name).read_bytes(),
                        f"{name} differs from the default render. Refresh docs/examples per README. "
                        f"Rendered: {actual['outputs']}, environment: {actual['environment']}",
                    )
            self.assertEqual(actual["rendererVersion"], expected["rendererVersion"])
            self.assertEqual(actual["publicStrategy"], expected["publicStrategy"])
            self.assertEqual(actual["iconSha256"], expected["iconSha256"])

    def test_two_text_watermarks_and_offline_manifest(self):
        with TemporaryDirectory() as tmp:
            destination = Path(tmp) / "two"
            data = public_strategy(validate(read_json(ROOT / "fixtures/mapping.json")))
            self.assertEqual(export(data, destination, TEMPLATES, LANGUAGES), 2)
            manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["networkRequests"], 0)
            self.assertEqual(manifest["analysisCalls"], 0)
            self.assertNotIn(b"\r", (destination / "strategy.public.json").read_bytes())
            self.assertIn("productCommit", manifest)
            self.assertEqual(manifest["iconSha256"], {})
            for row in manifest["outputs"]:
                with self.subTest(file=row["file"]):
                    footer = row["layout"]["watermark"]
                    self.assertEqual(footer["leftText"], "Made with GitHub · PoE2 Strategy Analyzer")
                    self.assertEqual(footer["rightText"], "墨客 MOK3 · 整理制作")
                    self.assertTrue(footer["textOnly"] and footer["singleLine"] and footer["fits"])
                    self.assertEqual(footer["leftInset"], 40)
                    self.assertEqual(footer["rightInset"], 40)
                    self.assertLessEqual(footer["baselineDelta"], 1)
                    self.assertGreaterEqual(footer["gap"], 24)


if __name__ == "__main__":
    unittest.main()
