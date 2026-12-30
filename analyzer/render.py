from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from importlib.metadata import version
import json
import math
from pathlib import Path
import platform
import re
import struct
import subprocess
from base64 import b64decode, b64encode
from functools import lru_cache
from markupsafe import Markup, escape
from tempfile import TemporaryDirectory

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from playwright.sync_api import sync_playwright

from .contract import ContractError, LANGUAGES, ROOT, read_json, require

TEMPLATES = {
    "standard-full": (1080, "template.standard"),
}
MAX_HEIGHT = 24_000
MAX_PIXELS = 34_560_000
PUBLIC_VERSION = "1.0.0"
RENDERER_VERSION = "1.3.2"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

ENV = Environment(loader=FileSystemLoader(ROOT / "templates"),
                  autoescape=select_autoescape(("html", "svg")),
                  undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
ENV.filters["index_by_id"] = lambda nodes: {node["id"]: node for node in nodes}


def allocation_detail(tree):
    selected = {node["id"] for node in tree["nodes"] if node["rank"]}
    if not selected:
        return None
    nearby = set(selected)
    for a, b in tree["edges"]:
        if a in selected or b in selected:
            nearby.update((a, b))
    nodes = [node for node in tree["nodes"] if node["id"] in nearby]
    if len(nodes) == len(tree["nodes"]):
        return None
    xs, ys = ([node[axis] for node in nodes] for axis in ("x", "y"))
    bounds = (min(xs) - 32, min(ys) - 32, max(xs) - min(xs) + 64, max(ys) - min(ys) + 64)
    return {"nodes": nodes, "edges": [(a, b) for a, b in tree["edges"] if a in nearby and b in nearby],
            "bounds": " ".join(map(str, bounds))}


ENV.filters["allocation_detail"] = allocation_detail


def excerpt(text):
    if len(text) <= 154:
        return text
    return text[:153].rstrip() + "…"


ENV.filters["excerpt"] = excerpt


def get_locales():
    locales = {locale: read_json(ROOT / f"locales/{locale}.json") for locale in LANGUAGES}
    keys = set().union(*(messages.keys() for messages in locales.values()))
    for locale, messages in locales.items():
        for key in sorted(keys):
            text = messages.get(key)
            require(isinstance(text, str) and text.strip(), f"missing_translation ({locale}, {key})")
    return locales


def format_number(value):
    if value and Decimal(format(value, ".2f")) == 0:
        return "<0.01" if value > 0 else ">−0.01"
    return format(value, ",.2f").rstrip("0").rstrip(".")


def currency_icons(directory):
    from base64 import b64encode

    images = {}
    if directory:
        for name in ("divine", "chaos", "exalted"):
            for extension in ("webp", "png"):
                path = Path(directory) / f"{name}.{extension}"
                if path.is_file():
                    require(path.stat().st_size <= 1024 * 1024, "currency_icon_too_large")
                    raw = path.read_bytes()
                    valid = raw.startswith(PNG_SIGNATURE) if extension == "png" else (
                        raw.startswith(b"RIFF") and raw[8:12] == b"WEBP")
                    require(valid, "invalid_currency_icon")
                    images[name] = f"data:image/{extension};base64," + b64encode(raw).decode("ascii")
                    break
    return images


def tablet_observation(text):
    # Ignore remaining charges in example item descriptions, not gameplay counts.
    return re.sub(r"(?:^|[，、。；,;])\s*(?:剩[余餘下]?|余|餘)\s*\d+\s*次(?:使用)?(?=[，、。；,;]|$)", "", text).lstrip("，、。；,; ")


ENV.filters["tablet_observation"] = tablet_observation


BADGE_KEYS = frozenset("atlas master tablet waystone build highlights loot route target check pack season cautions generic".split())


@lru_cache(maxsize=32)
def badge_uri(kind, warning=False):
    name = kind if kind in BADGE_KEYS else "generic"
    raw = (ROOT / "templates" / "badges" / (name + ".svg")).read_bytes()
    if warning:
        raw = raw.replace(b"#B6A382", b"#F4CD78")
    return "data:image/svg+xml;base64," + b64encode(raw).decode("ascii")


ENV.globals["badge_uri"] = badge_uri


def protect_ranges(text):
    number = r"[+−-]?\d+(?:[.,]\d+)*[%％]?"
    units = r"(?: ?(?:次|枚|块|塊|级|級|个|個|混沌石|神圣石|神聖石))?"
    pattern = rf"(?:提高|降低|增加|减少|減少) *{number}(?: *[–—~～至-] *{number})?" + units
    pattern += r"|(?<![\d.])\d+(?:\.\d+)?%?\s*[–—~～至-]\s*\d+(?:\.\d+)?%?" + units
    # Keep short CJK terms and signed modifiers together at line breaks.
    pattern += r"|位置|掉落|怪物|每[颗顆]|[等阶階][级級]|[几機]率|[词詞][缀綴]|稀有度|深[渊淵]|[+−]\d+(?:\.\d+)?%?"
    return Markup(re.sub(pattern, r'<span class="num-range">\g<0></span>', str(escape(text))))


def claim_numbers(text):
    # Apply markup only to numbers in escaped text, preserving range wrappers.
    return Markup(re.sub(r"(?<![#\d.])\d+(?:\.\d+)?%?", r"<b>\g<0></b>", str(protect_ranges(text))))


ENV.filters["claim_numbers"] = claim_numbers
ENV.filters["ranges"] = protect_ranges


def product_commit():
    if (ROOT / ".git").exists():
        try:
            return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                           timeout=5, text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return None


@lru_cache(maxsize=2)
def guide_font(locale):
    region = "TC" if locale == "zh-TW" else "SC"
    path = ROOT / "templates" / "fonts" / f"NotoSans{region}-Regular.otf"
    return b64encode(path.read_bytes()).decode("ascii")


def render_html(data, template_name, locale, messages):
    def t(key, **values):
        if key not in messages:
            raise ContractError(f"missing_translation ({locale}, {key})")
        return messages[key].format(**values)

    def editorial(text):
        # Only explicit template call sites opt in. Preserve embedded quotations.
        if locale not in ("zh-CN", "zh-TW") or not re.search(r"[时時]薪", text):
            return text
        if text in ("作者时薪下限", "作者時薪下限"):
            return t("author_hourly_floor")
        parts = re.split(r"""(「[^」]*」|『[^』]*』|“[^”]*”|‘[^’]*’|"[^"]*"|'[^']*')""", text)
        parts[::2] = [re.sub(r"[时時]薪", t("hourly_income"), part) for part in parts[::2]]
        return "".join(parts)

    def has_value(value):
        return value.strip() not in ("", t("not_provided"), t("unknown"))

    def visible_rows(rows):
        # A missing-source tag can accompany a substantive explanation.
        return [row for row in rows if "amount" in row or has_value(row["text"][locale])
                or row.get("label", {}).get(locale, "").strip() == t("required")]

    def grouped_filters(rows):
        """Combine consecutive plain filters with the same label and provenance."""
        result = []
        for row in rows:
            prev = result[-1] if result else None
            if (prev and row.get("label") and row["label"] == prev.get("label")
                    and row["provenance"] == prev["provenance"]
                    and "amount" not in row and "amount" not in prev
                    and has_value(row["text"][locale]) and has_value(prev["text"][locale])):
                text = prev["text"][locale] + "，" + row["text"][locale]
                result[-1] = {**prev, "text": {locale: text}}
            else:
                result.append(row)
        return result

    def date(value):
        day = datetime.fromisoformat(value).date()
        if locale == "en":
            month = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
            return f"{month[day.month - 1]} {day.day}, {day.year}"
        return day.strftime("%Y/%m/%d")

    return ENV.get_template(f"{template_name}.html").render(
        data=data, template_name=template_name, template_label=TEMPLATES[template_name][1],
        has_value=has_value, visible_rows=visible_rows, grouped_filters=grouped_filters,
        guide_font=guide_font(locale),
        icons=data.get("_icons", {}), locale=locale, t=t, editorial=editorial, date=date, number=format_number,
    )


LAYOUT = (ROOT / "templates/layout.js").read_text(encoding="utf-8")


MEASURE = r"""
() => {
  const by = selector => document.querySelector(selector);
  const box = element => element.getBoundingClientRect();
  const body = box(document.body);
  const footer = box(by('.watermark'));
  const left = box(by('.watermark-project'));
  const right = box(by('.watermark-author'));
  const baselines = [...document.querySelectorAll('.watermark .baseline')].map(node => box(node).bottom);
  const content = [...document.querySelectorAll('.hero *, main *, .output-meta *')];
  const nodes = [...document.querySelectorAll('.graph .node, .atlas-dot')];
  const digits = [...document.querySelectorAll('.graph text, .atlas-map text')].map(node =>
    parseFloat(getComputedStyle(node).fontSize) * node.getScreenCTM().a
  );
  const within = (rect, outer) => rect.left >= outer.left - 1 && rect.right <= outer.right + 1 &&
    rect.top >= outer.top - 1 && rect.bottom <= outer.bottom + 1;
  const lines = element => {
    const text = document.createRange();
    text.selectNodeContents(element.firstChild);
    return [...text.getClientRects()];
  };
  const leftLines = lines(by('.watermark-project'));
  const rightLines = lines(by('.watermark-author'));
  const title = by('h1');
  const range = document.createRange();
  range.selectNodeContents(title);
  const titleLines = [...range.getClientRects()];
  const titleFits = titleLines.every(line => within(line, box(title)));
  return {
    height: document.documentElement.scrollHeight,
    width: document.documentElement.scrollWidth,
    watermark: {
      baselineDelta: Math.abs(baselines[0] - baselines[1]),
      height: footer.height, leftInset: left.left, rightInset: body.right - right.right,
      gap: right.left - left.right,
      leftText: by('.watermark-project').textContent.trim(),
      rightText: by('.watermark-author').textContent.trim(),
      textOnly: by('.watermark').querySelectorAll('svg,img,picture,canvas').length === 0,
      singleLine: leftLines.length === 1 && rightLines.length === 1,
      fits: within(left, footer) && within(right, footer) && within(footer, body),
    },
    titleLines: titleLines.length, titleFits,
    contentFits: titleFits && content.every(node => within(box(node), body)) &&
      nodes.every(node => within(box(node), box(node.closest('svg')))),
    minNodeFontPx: digits.length ? Math.min(...digits) : null,
  };
}
"""


def layout(page, width, messages, prepare=False):
    issues = page.evaluate(LAYOUT, prepare)
    if issues:
        raise ContractError("layout: " + ", ".join(issues))
    measures = page.evaluate(MEASURE)
    height = math.ceil(measures["height"])
    require(measures["width"] == width and measures["contentFits"], "layout_overflow")
    require(0 < height <= MAX_HEIGHT and width * height <= MAX_PIXELS,
            f"layout_overflow ({width}x{height}, maxHeight={MAX_HEIGHT}, maxPixels={MAX_PIXELS})")
    footer = measures["watermark"]
    require(footer["fits"] and footer["textOnly"] and footer["singleLine"]
            and footer["leftText"] == "Made with GitHub · PoE2 Strategy Analyzer"
            and footer["rightText"] == messages["watermark_credit"] and footer["baselineDelta"] <= 1
            and footer["gap"] >= 24 and footer["height"] <= 84
            and footer["leftInset"] == footer["rightInset"] == 46, "watermark_geometry")
    minimum = measures["minNodeFontPx"]
    require(minimum is None or minimum >= 22, "node_text_too_small")
    return height, measures


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def public_json_text(data):
    def encode(value):
        if isinstance(value, Decimal):
            return str(value)
        raise TypeError(f"Unsupported JSON type {type(value).__name__}")

    return json.dumps(data, indent=2, ensure_ascii=False, default=encode, allow_nan=False)


def write_json(path, data):
    path.write_text(public_json_text(data) + "\n", encoding="utf-8", newline="\n")


def png_size(path):
    with path.open("rb") as stream:
        header = stream.read(24)
    require(len(header) == 24 and header[:8] == PNG_SIGNATURE and header[12:16] == b"IHDR",
            "invalid_png")
    return struct.unpack(">II", header[16:24])


def draw(page, stage, data, template, locale, messages, width):
    html = render_html(data, template, locale, messages)
    page.set_viewport_size({"width": width, "height": 720})
    page.set_content(html, wait_until="load")
    page.evaluate("Promise.all([...document.fonts].map(font => font.load()))")
    page.evaluate("document.fonts.ready")
    require(page.evaluate("Array.from(document.images).every(img => img.naturalWidth > 0)"),
            "invalid_currency_icon")
    height, measures = layout(page, width, messages, prepare=True)
    page.set_viewport_size({"width": width, "height": height})
    require(layout(page, width, messages)[0] == height, "unstable_layout")
    path = stage / f"{template}.{locale}.png"
    page.screenshot(path=path, animations="disabled", timeout=30_000)
    require(png_size(path) == (width, height), "unexpected_png_dimensions")
    return {
        "file": path.name, "template": template, "locale": locale, "width": width,
        "height": height, "sha256": sha(path), "layout": measures,
    }


def checkpoint_draw(page, stage, checkpoint, data, template, locale, messages, width):
    import shutil
    if checkpoint is None:
        return draw(page, stage, data, template, locale, messages, width)
    checkpoint = checkpoint / RENDERER_VERSION
    checkpoint.mkdir(parents=True, exist_ok=True)
    stem = f"{template}.{locale}"
    saved = checkpoint / stem
    if not saved.exists():
        with TemporaryDirectory(dir=checkpoint) as tmp:
            tile = Path(tmp) / "tile"
            tile.mkdir()
            row = draw(page, tile, data, template, locale, messages, width)
            write_json(tile / "row.json", row)
            try:
                tile.rename(saved)
            except OSError:
                if not saved.is_dir():
                    raise
    row = json.loads((saved / "row.json").read_bytes())
    name = stem + ".png"
    require(row["file"] == name and row["template"] == template and row["locale"] == locale
            and row["width"] == width and sha(saved / name) == row["sha256"],
            "render_checkpoint_invalid")
    shutil.copyfile(saved / name, stage / name)
    return row


def export(data, output, templates, languages, width_override=None, *, checkpoint=None, private_preview=False, icon_dir=None):
    output = Path(output).resolve()
    require(not output.exists(), "output_directory_exists")
    locales = get_locales()
    render_data = {**data, "_icons": currency_icons(icon_dir)}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".poe2-", dir=output.parent) as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        with sync_playwright() as worker:
            browser = worker.chromium.launch(headless=True, args=["--disable-background-networking"])
            context = browser.new_context(offline=True, device_scale_factor=1, service_workers="block")
            network = []
            context.on("request", lambda request: network.append(request.url))
            context.route("**/*", lambda route: route.abort())
            page = context.new_page()
            outputs = [
                checkpoint_draw(page, stage, checkpoint, render_data, template, locale, locales[locale],
                     width_override or TEMPLATES[template][0])
                for template in templates
                for locale in languages
            ]
            require(not network, "unexpected_resource_request")
            browser_version = browser.version
            browser.close()
        if private_preview:
            write_json(stage / "preview.private.json", {"status":"private_preview", "outputs":outputs})
            stage.rename(output)
            return len(outputs)
        public_file = stage / "strategy.public.json"
        write_json(public_file, {"publicVersion": PUBLIC_VERSION, **data})
        write_json(stage / "manifest.json", {
            "productCommit": product_commit(),
            "iconSha256": {key: sha256(b64decode(uri.split(",", 1)[1])).hexdigest()
                           for key, uri in render_data["_icons"].items()},
            "rendererVersion": RENDERER_VERSION, "strategySchemaVersion": data["schemaVersion"],
            "registryVersion": data["registryVersion"], "demo": data["demo"],
            "reviewStatus": data["reviewStatus"], "analysisCalls": 0, "networkRequests": len(network),
            "exportedAt": datetime.now(timezone.utc).isoformat(),
            "environment": {"python": platform.python_version(), "chromium": browser_version,
                            "playwright": version("playwright"), "platform": platform.system()},
            "publicStrategy": {"file": public_file.name, "sha256": sha(public_file)},
            "outputs": outputs,
        })
        require(not output.exists(), "output_directory_exists")
        stage.rename(output)
    return len(outputs)
