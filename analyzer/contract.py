from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker, validators

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE / "assets" if (PACKAGE / "assets").is_dir() else PACKAGE.parent
CURRENT_VERSION = "1.1.0"
LANGUAGES = ("zh-CN", "zh-TW")
SETUPS = ("tablets", "maps", "boss", "build")


class ContractError(ValueError):
    pass


def reject_constant(_value):
    raise ContractError("invalid_json_number")


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"),
                          parse_float=Decimal, parse_constant=reject_constant)
    except RecursionError:
        raise ContractError("invalid_json") from None


def valid_source_url(value):
    """A source is an absolute HTTP(S) URL, never a credential or local path."""
    if not isinstance(value, str) or not value or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        return False
    if re.search(r"[^A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]", value) or re.search(r"%(?![0-9a-fA-F]{2})", value):
        return False
    try:
        parts = urlsplit(value)
        return bool(parts.scheme in ("http", "https") and parts.hostname
                    and parts.username is None and parts.password is None
                    and (parts.port is None or 0 < parts.port <= 65535))
    except ValueError:
        return False


SOURCE_FORMATS = FormatChecker()


@SOURCE_FORMATS.checks("uri")
def source_uri_format(value):
    return not isinstance(value, str) or valid_source_url(value)


def require(condition, code):
    if not condition:
        raise ContractError(code)


def migrate(data):
    require(isinstance(data, dict), "root: invalid_strategy")
    version = data.get("schemaVersion")
    if version == CURRENT_VERSION:
        return data
    require(version == "1.0.0", "schemaVersion: unsupported_schema_version (supported: 1.0.0, 1.1.0)")
    check_schema(LEGACY_VALIDATOR, data)
    return {**data, "schemaVersion": CURRENT_VERSION, "internal": {}}


SCHEMA = read_json(ROOT / "specs/strategy.schema.json")
TYPE_CHECKER = Draft202012Validator.TYPE_CHECKER.redefine(
    "integer",
    lambda checker, value: (
        Draft202012Validator.TYPE_CHECKER.is_type(value, "integer")
        or (isinstance(value, Decimal) and value == value.to_integral_value())
    ),
)
StrategyValidator = validators.extend(Draft202012Validator, type_checker=TYPE_CHECKER)
VALIDATOR = StrategyValidator(SCHEMA, format_checker=SOURCE_FORMATS)
LEGACY_VALIDATOR = StrategyValidator(
    read_json(ROOT / "specs/strategy-1.0.0.schema.json"), format_checker=SOURCE_FORMATS
)


def registry_entry(game, demo):
    for entry in read_json(ROOT / "registry/index.json"):
        if entry["game"] == game and (demo or not entry["demoOnly"]):
            return entry
    raise ContractError("game: registry_unavailable")


def registry_for(data):
    entry = registry_entry(data["game"], data["demo"])
    registry = read_json(ROOT / "registry" / entry["file"])
    if "realmLabel" in entry:
        registry["display"]["realm"] = entry["realmLabel"]
    if "demoRealms" in data:
        require(data["demo"], "demoRealms: synthetic_only")
        for language in LANGUAGES:
            game = {**data["game"], "realm": data["demoRealms"][language]}
            alternate = registry_entry(game, True)
            require(entry["file"] == alternate["file"] and "realmLabel" in alternate,
                    "demoRealms: incompatible_rules")
            registry["display"]["realm"][language] = alternate["realmLabel"][language]
    return registry


def unique(values, code):
    require(len(values) == len(set(values)), code)


def validate_localized(value, path=""):
    if isinstance(value, dict):
        if set(LANGUAGES) <= set(value) and all(isinstance(t, str) for t in value.values()):
            for lang, text in value.items():
                require(text.strip(), f"{path}.{lang}: blank_translation")
        else:
            for key, item in value.items():
                validate_localized(item, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            validate_localized(item, f"{path}[{index}]")


def validate_tree(tree, strategy, registry):
    mechanic = tree["mechanicId"]
    if tree["kind"] in ("mechanic", "rune"):
        require(mechanic in strategy["mechanics"], "undeclared_mechanic")
    else:
        require(mechanic is None, "atlas_has_mechanic")
    if "inactiveSlots" in tree:
        require("observedSlots" in tree, "missing_slot_positions")
    if tree.get("partial") or "observedSlots" in tree:
        require(registry["layout"] == "vertical" and tree["status"] == "provided"
                and tree["selections"] and tree["factIds"], "missing_observation_evidence")
    if tree.get("partial"):
        require(tree["kind"] == "atlas", "invalid_partial_tree")
    if tree["status"] != "provided":
        require(tree["treeId"] is None and tree["version"] is None and not tree["selections"],
                "unprovided_tree_has_data")
        return

    graph = registry["trees"].get(tree["treeId"])
    require(graph and graph["kind"] == tree["kind"] and graph["mechanicId"] == mechanic
            and tree["version"] == strategy["game"]["registryVersion"], "unknown_tree_version")
    selected = {selection["nodeId"] for selection in tree["selections"]}
    unique([selection["nodeId"] for selection in tree["selections"]], "duplicate_selected_node")
    require(sum(selection["rank"] for selection in tree["selections"]) <= graph["budget"],
            "tree_budget_exceeded")
    ranks = {node["id"]: node["maxRank"] for node in graph["nodes"]
             if node.get("state", "unselected") == "unselected"}
    for selection in tree["selections"]:
        require(selection["nodeId"] in ranks and selection["rank"] <= ranks[selection["nodeId"]],
                "invalid_node_or_rank")
        if "effect" in selection:
            require(tree["kind"] == "rune", "effect requires rune")
        if selection.get("ringOnly"):
            require(tree["kind"] != "rune" and selection.get("important", True),
                    "ringOnly requires an important tree node")
    if "inactiveSlots" in tree:
        inactive = tree["inactiveSlots"]
        unique(list(inactive.values()), "duplicate_inactive_node")
        require(set(inactive.values()) <= {node["id"] for node in graph["nodes"]} - selected
                and all(1 <= int(pos) <= len(graph["nodes"]) and int(pos) not in tree["observedSlots"]
                        for pos in inactive), "invalid_inactive_slots")
    if "slotNodeIds" in tree:
        require("observedSlots" in tree and set(tree["slotNodeIds"]) == selected, "invalid_slot_nodes")
    if "observedSlots" in tree:
        slots = tree["observedSlots"]
        require(tree["kind"] == "rune" and len(slots) == len(selected)
                and max(slots) <= len(graph["nodes"]), "invalid_observed_slots")
    if selected and "start" in graph and not tree.get("partial"):
        if registry["layout"] == "vertical":
            selected.add(graph["start"])
        reached = {graph["start"]} & selected
        while True:
            neighbors = {b for a, b in graph["edges"] if a in reached}
            neighbors.update(a for a, b in graph["edges"] if b in reached)
            expanded = reached | (neighbors & selected)
            if expanded == reached:
                break
            reached = expanded
        require(reached == selected, "disconnected_selection")


def check_schema(validator, data):
    error = next(validator.iter_errors(data), None)
    if error:
        while error.validator == "anyOf" and isinstance(error.instance, dict):
            nested = next((e for e in error.context if e.validator != "type" or e.path), None)
            if nested is None:
                break
            error = nested
        path = ".".join(map(str, error.absolute_path)) or "root"
        if error.validator == "required":
            path += "." + next(key for key in error.validator_value if key not in error.instance)
        raise ContractError(f"schema_validation_failed ({path}, {error.validator})")


def source_author(attribution):
    author = (attribution.get("author") or "").strip()
    if author.casefold() in {"bilibili", "哔哩哔哩", "youtube"} and video_source(attribution)[0]:
        return ""
    return author


def video_source(attribution):
    """Return video status and only the public BV identifier, never URL parameters."""
    url = urlsplit(attribution["sourceUrl"] or "")
    host = (url.hostname or "").lower()
    labels = " ".join(attribution.get("sourceLabel", {}).values())
    match = re.search(r"\bBV[A-Za-z0-9]{10}\b", labels)
    if not match and (host == "bilibili.com" or host.endswith(".bilibili.com")):
        match = re.match(r"/video/(BV[A-Za-z0-9]{10})(?:/|$)", url.path)
        if match:
            return True, match[1]
    if match:
        return True, match[0]
    platforms = ("bilibili.com", "b23.tv", "youtube.com", "youtu.be")
    video = any(host == site or host.endswith("." + site) for site in platforms)
    return video or bool(re.search(r"视频|視頻|影片|\bvideo\b", labels, re.I) or "/video/" in url.path), None


def validate_guide(guide):
    if "tabletSlots" in guide:
        require(sum(card["quantity"] for card in guide["tablets"]) <= guide["tabletSlots"],
                "guide.tablets: quantity exceeds tabletSlots")
    for chapter, blocks in guide.get("blocks", {}).items():
        for i, block in enumerate(blocks):
            path = f"guide.blocks.{chapter}[{i}]"
            if block["kind"] == "cells":
                require(len(block["symbols"]) == len(block["labels"]) - 1,
                        path + ".symbols: supply one operator per gap")
            for j, card in enumerate(block.get("cards", [])):
                for text in [card["title"], *card["actions"]]:
                    for lang in LANGUAGES:
                        field = f"{path}.cards[{j}].{lang}"
                        if block["kind"] != "steps":
                            require(not re.search("[→↓]", text[lang]), field + ": remove sequence arrow")
                        elif len(block["cards"]) <= 3:
                            require(not re.search(r"[，。,\.]\s*$", text[lang], re.MULTILINE),
                                    field + ": remove trailing punctuation")


def validate(raw):
    data = migrate(raw)
    check_schema(VALIDATOR, data)
    attribution = data["attribution"]
    if not source_author(attribution):
        require(video_source(attribution)[0], "attribution.author: missing_author")
    validate_localized(data)
    registry = registry_for(data)
    modules = data["modules"]
    tablets = modules["tablets"]
    if tablets.get("tabletIds"):
        require(tablets["status"] == "provided" and
                set(tablets["tabletIds"]) <= set(registry["tabletIds"]), "unknown_tablet")
    master = modules["master"]
    if master["status"] == "provided":
        require(registry.get("masters"), "modules.master: master_options_unavailable")
        limit = registry.get("masterLimit")
        require(type(limit) is int and limit > 0, "modules.master: master_limit_unavailable")
        require(len(master["selectedIds"]) == limit,
                "modules.master.selectedIds: invalid_master_count")
        require(set(master["optionIds"]) == set(registry["masters"]), "modules.master.optionIds: unknown_master_option")
        require(set(master["selectedIds"]) <= set(master["optionIds"]), "modules.master.selectedIds: unknown_master_selection")

    facts = [fact["id"] for fact in data["facts"]]
    unique(facts, "facts: duplicate_fact")
    guide = data.get("guide", {})
    validate_guide(guide)
    hourly = guide.get("hourly", {})
    if hourly.get("floor"):
        source = next((f for f in data["facts"] if f["id"] == hourly.get("factId")), None)
        require(source is not None and "amountMax" not in source, "invalid_hourly_floor")
    evidence = data.get("internal", {}).get("evidence", {})
    for fact in data["facts"]:
        if "amountMax" in fact:
            require(fact["amountMax"] > fact["amount"], "facts: invalid_amount_range")
        require(all(ref in evidence for ref in fact["evidenceIds"]),
                f"facts.{fact['id']}.evidenceIds: unknown_evidence_reference")
    known_facts = set(facts)
    def check_refs(values, path):
        for index, ref in enumerate(values):
            require(ref in known_facts, f"{path}[{index}]: unknown_fact_reference")

    check_refs(master["factIds"], "modules.master.factIds")
    unique([tree["id"] for tree in modules["trees"]], "modules.trees: duplicate_tree")
    counts = Counter(t["treeId"] for t in modules["trees"] if t["status"] == "provided")
    for index, tree in enumerate(modules["trees"]):
        path = f"modules.trees[{index}]"
        try:
            if registry["layout"] == "vertical":
                require(("activity" in tree) == ("condition" in tree), "incomplete_setup")
                if tree["status"] == "provided":
                    require(counts[tree["treeId"]] == 1 or "activity" in tree, "missing_activity_condition")
            validate_tree(tree, data, registry)
        except ContractError as error:
            raise ContractError(f"{path}: {error}") from error
        check_refs(tree["factIds"], path + ".factIds")
        for position, selection in enumerate(tree["selections"]):
            require(selection["factId"] in known_facts,
                    f"{path}.selections[{position}].factId: unknown_fact_reference")
    for key in SETUPS:
        check_refs(modules[key]["factIds"], f"modules.{key}.factIds")
    for key in ("highlights", "cautions"):
        check_refs(modules[key], f"modules.{key}")

    validate_economy(data["economy"], data["game"], known_facts)
    from .review import effective_review
    return {**data, "review": effective_review(data)}


def validate_economy(economy, game, known_facts):
    unique([row["id"] for row in economy["items"]], "economy.items: duplicate_drop")
    unique([row["id"] for row in economy["costs"]], "economy.costs: duplicate_cost")
    for group in ("items", "costs"):
        for index, row in enumerate(economy[group]):
            require(row["factId"] in known_facts, f"economy.{group}[{index}].factId: unknown_fact_reference")
    failures = economy.get("failedRuns")
    require(failures is None or economy["runCount"] is None or failures <= economy["runCount"],
            "invalid_failed_run_count")
    for cost in economy["costs"]:
        allocation = cost.get("allocation")
        if allocation:
            require(cost["amountDivine"] is None and allocation["sampleUses"] <= allocation["totalUses"],
                    "invalid_cost_allocation")
    observations = [row["observationId"] for row in economy["items"] if "observationId" in row]
    unique(observations, "duplicate_drop_observation")
    signatures = {}
    from .review import strategy_json
    for row in economy["items"]:
        signature = strategy_json({k:v for k,v in row.items() if k not in ("id","observationId")},sort=True)
        if signature in signatures:
            require(row.get("observationId") and signatures[signature], "ambiguous_duplicate_drop")
        signatures[signature] = row.get("observationId")
    points = {datetime.fromisoformat(item["price"]["valuedAt"]).astimezone(timezone.utc).date()
              for item in economy["items"] if item["price"] and item["price"]["valuedAt"]}
    require(len(points) <= 1 or economy.get("historicalRevaluation"), "mixed_valuation_dates")
    rates = {}
    for index, item in enumerate(economy["items"]):
        price = item["price"]
        if price:
            require(price["sourceUrl"] is None or valid_source_url(price["sourceUrl"]),
                    f"economy.items[{index}].price.sourceUrl: invalid_source_url")
            require(all(price[key] == game[key] for key in ("patch", "league", "realm")),
                    f"economy.items[{index}].price: incompatible_price_context")

            if "comparableRange" in price:
                low, high = price["comparableRange"]
                require(low <= high and (price["unitPrice"] is None or low <= price["unitPrice"] <= high),
                        "invalid_comparable_range")
            currency = price["currency"].strip().casefold()
            rate = price["rateToDivine"]
            require(currency and (currency != "divine" or rate in (None, 1)),
                    "incompatible_currency_rate")
            if rate and price["valuedAt"]:
                key = (currency, datetime.fromisoformat(price["valuedAt"]))
                require(rates.setdefault(key, rate) == rate, "conflicting_currency_rates")
