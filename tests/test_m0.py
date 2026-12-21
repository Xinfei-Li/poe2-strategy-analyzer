import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from analyzer.contract import ROOT, read_json


class PublicCliTests(unittest.TestCase):
    def cli(self, *args, expected=0):
        result = subprocess.run([sys.executable, "-X", "utf8", "-m", "analyzer", *args],
                                cwd=ROOT, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout if expected == 0 else result.stderr

    def test_examples_and_field_errors(self):
        for name in ("mapping", "bossing", "missing-information"):
            self.cli("validate", ROOT / "fixtures" / f"{name}.json")
        for name, field in (("duplicate-master", "modules.master.selectedIds"),
                            ("excess-master", "modules.master.selectedIds"),
                            ("missing-translation", "title.zh-TW")):
            path = ROOT / "fixtures/invalid" / f"{name}.json"
            with self.subTest(name=name), TemporaryDirectory() as tmp:
                out = Path(tmp) / "public.json"
                self.assertIn(field, self.cli("export-public", path, "--out", out, expected=1))
                self.assertFalse(out.exists())

    def test_migrate_custom_legacy_input(self):
        with TemporaryDirectory() as tmp:
            source, upgraded = (Path(tmp) / name for name in ("custom.json", "upgraded.json"))
            raw = json.loads((ROOT / "fixtures/mapping.json").read_text(encoding="utf-8"))
            raw["title"]["zh-CN"] = "Custom legacy strategy"
            raw["economy"]["durationHours"] = 123456
            source.write_text(json.dumps(raw).replace("123456", "3.123456789012345678901"),
                              encoding="utf-8")
            original = source.read_bytes()
            self.assertIn("1.0.0 -> 1.1.0", self.cli("migrate", source, "--out", upgraded))
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(read_json(upgraded), {**read_json(source), "schemaVersion": "1.1.0", "internal": {}})
            self.cli("validate", upgraded)
            self.cli("migrate", source, "--out", source, expected=1)
            self.assertEqual(source.read_bytes(), original)
            raw["schemaVersion"] = "42.0.0"
            source.write_text(json.dumps(raw), encoding="utf-8")
            self.assertIn("schemaVersion: unsupported_schema_version", self.cli("validate", source, expected=1))

    def test_private_evidence_projection(self):
        with TemporaryDirectory() as tmp:
            source, out = (Path(tmp) / name for name in ("edited.json", "public.json"))
            data = json.loads((ROOT / "fixtures/missing-information.json").read_text(encoding="utf-8"))
            data["title"]["zh-CN"] = "Edited public title"
            data["internal"]["evidence"] = {"DEMO_PRIVATE_ID": {"source": "test", "locator": "line 1"}}
            data["facts"][0]["evidenceIds"] = ["DEMO_PRIVATE_ID"]
            data["attribution"]["sourceUrl"] = "https://example.invalid/DEMO_PRIVATE_URL"
            source.write_text(json.dumps(data), encoding="utf-8")
            self.cli("export-public", source, "--out", out)
            result = out.read_text(encoding="utf-8")
            self.assertNotIn("DEMO_PRIVATE", result)
            dto = json.loads(result)
            self.assertNotIn("internal", dto)
            self.assertEqual(dto["master"]["options"], [])
            self.assertEqual(dto["title"]["zh-CN"], "Edited public title")
