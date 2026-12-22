"""Validate user-authored JSON and render locally, without service adapters."""
import argparse
from decimal import DecimalException
import json
from pathlib import Path
import sys

from playwright.sync_api import Error as BrowserError

from .contract import ContractError, LANGUAGES, ROOT, migrate, read_json, validate, source_author
from .public import public_strategy, select_languages
from .render import PUBLIC_VERSION, TEMPLATES, export, public_json_text
from .review import pending, publication_status, strategy_json


def write_new(path, content):
    try:
        stream = path.open("x", encoding="utf-8")
    except FileExistsError:
        raise ContractError("out: output_already_exists") from None
    try:
        with stream:
            stream.write(content + "\n")
    except OSError:
        path.unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="poe2-strategy",
        description="Offline JSON validation and PNG rendering. No accounts or AI keys required.",
        epilog="Supports strategy schema 1.0.0/1.1.0 and bundled game registries. "
               "No link, video or image analysis is included. See QUICKSTART.md for editable fields.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    example = commands.add_parser("example", help="Copy a bundled synthetic JSON to edit")
    example.add_argument("--name", choices=("atlas", "mapping", "bossing", "missing-information"), default="atlas")
    example.add_argument("--out", type=Path, required=True)
    commands.add_parser("validate", help="Check a user-authored strategy JSON").add_argument("input", type=Path)
    for name, help_text in (("migrate", "Upgrade legacy strategy JSON"),
                            ("export-public", "Export only public display fields"),
                            ("render", "Generate PNGs with one detailed template in Simplified and Traditional Chinese")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("input", type=Path)
        command.add_argument("--out", type=Path, required=True)
        if name in ("export-public", "render"):
            command.add_argument("--languages", nargs="+", choices=[*LANGUAGES, "all"], default=["all"])
        if name == "render":
            command.add_argument("--templates", nargs="+", help=argparse.SUPPRESS)
            command.add_argument("--icon-dir", type=Path, help="Local currency WebP or PNG directory")
            command.add_argument("--width", type=int, choices=[1080, 1440], help="Override canvas width")
    args = parser.parse_args(argv)
    if getattr(args, "templates", None):
        parser.error("--templates is retired. Remove it to render standard-full.")
    try:
        if args.command == "example":
            write_new(args.out, (ROOT / "fixtures" / f"{args.name}.json").read_text(encoding="utf-8").rstrip())
            print("OK: synthetic example copied; edit both Chinese language fields before rendering")
            return 0
        raw = read_json(args.input)
        if args.command == "migrate" and isinstance(raw, dict) and raw.get("schemaVersion") == "1.0.0":
            upgraded = migrate(raw)
            unresolved = sorted({ref for fact in upgraded["facts"] for ref in fact["evidenceIds"]})
            if unresolved:
                upgraded["review"] = pending("manual")
                write_new(args.out, strategy_json(upgraded))
                print(f"Draft migrated; resolve internal.evidence for {len(unresolved)} IDs before publication")
                return 0
        data = validate(raw)
        if args.command == "validate":
            attribution = data["attribution"]
            if not source_author(attribution):
                print("WARNING: 视频来源缺少作者名，请填写 attribution.author（仍可出图）", file=sys.stderr)
            print("OK: strategy validated against the bundled registry")
        elif args.command == "migrate":
            write_new(args.out, strategy_json(data))
            print(f"OK: schemaVersion {raw['schemaVersion']} -> {data['schemaVersion']}")
        else:
            # A superseded approval may render only with the unreviewed footer.
            stale = (raw.get("review", {}).get("humanStatus") == "approved"
                     and data["review"]["humanStatus"] == "not_reviewed")
            if args.command != "render" or not stale:
                publication_status(data)
            languages = LANGUAGES if "all" in args.languages else tuple(dict.fromkeys(args.languages))
            dto = select_languages(public_strategy(data), languages)
            if args.command == "export-public":
                write_new(args.out, public_json_text({"publicVersion": PUBLIC_VERSION, **dto}))
                print("OK: exported public JSON")
            else:
                count = export(dto, args.out, TEMPLATES, languages, args.width, icon_dir=args.icon_dir)
                print(f"OK: generated {count} PNG files in {args.out}")
        return 0
    except ContractError as error:
        print(f"ERROR: {error}", file=sys.stderr)
    except (json.JSONDecodeError, UnicodeError):
        print("ERROR: invalid_json", file=sys.stderr)
    except BrowserError:
        print("ERROR: browser_render_failed (run python -m playwright install chromium during setup)", file=sys.stderr)
    except DecimalException:
        print("ERROR: invalid_numeric_range", file=sys.stderr)
    except OSError:
        print("ERROR: input_or_output_unavailable", file=sys.stderr)
    return 1
