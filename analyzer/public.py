from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

from .contract import LANGUAGES, registry_for, SETUPS, require, source_author, video_source
from .economy import estimate


def select_languages(value, languages):
    if isinstance(value, list):
        return [select_languages(item, languages) for item in value]
    if isinstance(value, dict):
        if set(LANGUAGES) <= set(value) and all(isinstance(v, str) for v in value.values()):
            return {lang: value[lang] for lang in languages}
        return {k: item if k == "values" else select_languages(item, languages) for k, item in value.items()}
    return value


def atlas_diagram(graph, selections, tree):
    """Preserve registry geometry and assign matching map and legend numbers."""
    nodes = [
        {"id": node["id"], "selected": node["id"] in selections,
         **{key: node[key] for key in ("x", "y", "major") if key in node},
         "label": {lang: node["label"].get(lang, "") for lang in LANGUAGES}}
        for node in graph["nodes"]
    ]
    if graph["kind"] == "rune":
        for node in nodes:
            selection = selections.get(node["id"], {})
            if "effect" in selection:
                node["effect"] = selection["effect"]
        by_id = {node["id"]: node for node in nodes}
        order = graph.get("slotOrder", list(by_id))
        if "observedSlots" in tree:
            # Older observations identify lit positions without identifying their skills.
            known = {int(pos): node for pos, node in tree.get("inactiveSlots", {}).items()}
            known.update(zip(tree["observedSlots"], tree.get("slotNodeIds", [])))
            # An explicit observation wins. Never assign an unverified name to a
            # lit position, or duplicate a selected skill in a different cell.
            for i, node_id in enumerate(order, 1):
                if i not in tree["observedSlots"] and node_id not in selections and node_id not in known.values():
                    known.setdefault(i, node_id)
            return {"slots": [{"position": i, "selected": i in tree["observedSlots"],
                               **({key: by_id[known[i]][key] for key in ("label", "effect")
                                   if key in by_id[known[i]]} if i in known else {})}
                              for i in range(1, len(nodes) + 1)]}
        return {"slots": [by_id[node_id] for node_id in order]}

    nodes.sort(key=lambda node: (node["y"], node["x"]))
    legend = [node for node in nodes if node["selected"] or (node.get("major") and not tree.get("partial"))]
    choices = any("choice" in selection for selection in selections.values())
    for number, node in enumerate(legend, 1):
        selection = selections.get(node["id"], {})
        if not choices:
            node["number"] = number
        elif "choice" in selection:
            node["number"] = selection["choice"]
        elif node.get("major") and node["selected"]:
            node["number"] = "?"
        node["important"] = selection.get("important", node["selected"])
        if selection.get("ringOnly"):
            node["ringOnly"] = True

    x, y = graph["origin"]
    nodes.append({"id": graph["start"], "x": x, "y": y, "selected": not tree.get("partial"), "start": True})
    bounds = []
    for axis in ("x", "y"):
        coords = [node[axis] for node in nodes]
        bounds.append((min(coords) - 135, max(coords) - min(coords) + 270))
    (left, width), (top, height) = bounds
    return {"choices": choices, "partial": tree.get("partial", False), "points": nodes, "edges": graph["edges"], "legend": legend,
            "viewBox": f"{left} {top} {width} {height}"}


def public_strategy(data):
    """Build the rendering DTO. Source URLs and evidence are intentionally absent."""
    attribution = data["attribution"]
    _, bv = video_source(attribution)
    label = attribution.get("sourceLabel")
    if bv:
        label = {lang: bv for lang in LANGUAGES}
    registry = registry_for(data)
    facts = {fact["id"]: {k: fact[k] for k in ("text", "provenance", "label", "amount", "amountMax", "currency", "income", "group")
                          if k in fact}
             for fact in data["facts"]}
    modules = data["modules"]
    for group in ("display", "masters", "mechanics", "tabletIds"):
        for key, labels in registry[group].items():
            for language in LANGUAGES:
                text = labels.get(language)
                require(isinstance(text, str) and text.strip(),
                        f"missing_translation (registry.{group}.{key}.{language})")

    def tags(refs):
        return list(dict.fromkeys(facts[ref]["provenance"] for ref in refs))

    master = modules["master"]
    trees = []
    for tree in modules["trees"]:
        graph = registry["trees"].get(tree["treeId"])
        selections = {entry["nodeId"]: entry for entry in tree["selections"]}
        refs = tree["factIds"] + [entry["factId"] for entry in selections.values()]
        mechanic = tree["mechanicId"]
        name = registry["mechanics"].get(mechanic)
        if name is None and mechanic is not None:
            name = dict.fromkeys(LANGUAGES, mechanic)
        if registry["layout"] == "vertical" and graph:
            if not selections:
                if tree["kind"] == "atlas":
                    trees.append({
                        "kind": "atlas", "mechanic": graph["label"], "status": "not_provided",
                        "tags": tags(refs), "nodes": [], "edges": [],
                        "activity": tree.get("activity"), "condition": tree.get("condition"),
                    })
                continue
            labels = {node["id"]: {lang: node["label"].get(lang, "") for lang in LANGUAGES}
                      for node in graph["nodes"]}
            diagram = atlas_diagram(graph, selections, tree)
            annotated = tree.get("partial") or any("choice" in item for item in selections.values())
            described = set()
            if annotated:
                for node in diagram["legend"]:
                    if node["important"] and not node.get("ringOnly"):
                        ref = selections[node["id"]]["factId"]
                        if ref not in described:
                            node["note"] = facts[ref]
                            described.add(ref)
            trees.append({
                "kind": tree["kind"], "mechanic": graph["label"], "status": tree["status"],
                "tags": tags(refs), "activity": tree.get("activity"), "condition": tree.get("condition"),
                "diagram": diagram,
                **({"tip": tree["tip"]} if "tip" in tree else {}),
                **({"badgeKind": tree["treeId"]} if tree["kind"] == "rune" else {}),
                "partial": tree.get("partial", False),
                "details": [facts[ref] for ref in tree["factIds"] if ref not in described]
                           if annotated or tree.get("observedSlots") else [],
                "spent": sum(item["rank"] for item in selections.values()), "budget": graph["budget"],
                "nodes": [{"id": key, "label": labels.get(key), "rank": item["rank"]}
                          for key, item in selections.items()],
            })
            continue
        trees.append({
            "kind": tree["kind"], "mechanic": name, "status": tree["status"], "tags": tags(refs),
            "edges": graph["edges"] if graph else [],
            "nodes": [{
                "id": node["id"], "x": node["x"], "y": node["y"],
                "rank": selections[node["id"]]["rank"] if node["id"] in selections else None,
                "state": "selected" if node["id"] in selections else node["state"],
            } for node in graph["nodes"]] if graph else [],
        })
    described = {tree["mechanicId"] for tree in modules["trees"]}
    vertical = registry["layout"] == "vertical"
    if vertical and data["strategyType"] == "mapping" and None not in described:
        trees.insert(0, {"kind": "atlas", "status": "not_provided", "nodes": [], "tags": []})
    for mechanic in data["mechanics"]:
        if vertical and mechanic not in registry["mechanics"]:
            continue
        if mechanic not in described:
            name = registry["mechanics"].get(mechanic, dict.fromkeys(LANGUAGES, mechanic))
            trees.append({"kind": "mechanic", "mechanic": name, "status": "not_provided",
                          "tags": [], "nodes": [], "edges": []})

    boss = modules["boss"]
    boss_ids = boss["factIds"] if boss["status"] != "not_applicable" else []
    placed = {ref for key in ("maps", "tablets", "build")
              if modules[key]["status"] != "not_applicable" for ref in modules[key]["factIds"]}
    guide_ids = [ref for ref in dict.fromkeys(boss_ids + modules["highlights"]) if ref not in placed]
    income = [key for key in guide_ids if facts[key].get("income")]
    guide_ids = [key for key in guide_ids if key not in income]
    hourly = data.get("guide", {}).get("hourly")
    rate = None
    if hourly:
        if "factId" in hourly:
            ref = hourly["factId"]
            require(ref in income and "amount" in facts[ref]
                    and facts[ref]["provenance"] in ("source_confirmed", "author_supplement"),
                    "invalid_hourly_source")
            rate = facts[ref]
            income.remove(ref)
        else:
            scenario = hourly["scenario"]
            require(scenario["priceMin"] <= scenario["priceMax"], "invalid_hourly_range")
            units = Decimal(str(scenario["unitsPerMap"])) * 60
            minutes = Decimal(str(scenario["minutes"]))

            def endpoint(key, rounding):
                value = units * Decimal(str(scenario[key])) / minutes
                return float(value.quantize(Decimal("0.1"), rounding=rounding))

            low = endpoint("priceMin", ROUND_FLOOR)
            high = endpoint("priceMax", ROUND_CEILING)
            rate = {"amount": low, "currency": scenario["currency"]}
            if high != low:
                rate["amountMax"] = high
    setups = {
        key: {"status": modules[key]["status"], "facts": [facts[ref] for ref in modules[key]["factIds"]]}
        for key in SETUPS
    }
    setups["tablets"]["labels"] = [
        registry["tabletIds"][key] for key in modules["tablets"].get("tabletIds", [])
    ]
    return {
        "guide": data.get("guide", {}),
        "schemaVersion": data["schemaVersion"], "demo": data["demo"], "title": data["title"],
        "sourceLabel": label,
        "author": source_author(attribution), "sourcePublishedAt": data["sourcePublishedAt"],
        "generatedAt": data["generatedAt"], "strategyType": data["strategyType"],
        "registryVersion": data["game"]["registryVersion"], "game": registry["display"],
        "reviewStatus": data["review"]["humanStatus"],
        **({"reviewedAt": data["review"]["reviewedAt"][:10]}
           if data["review"]["humanStatus"] == "approved" else {}),
        "master": {
            "status": master["status"], "tags": tags(master["factIds"]),
            "facts": [facts[ref] for ref in master["factIds"]],
            "options": [{"label": registry["masters"][option], "selected": option in master["selectedIds"]}
                        for option in registry["masters"] if option in master["optionIds"]],
        },
        "projectTranslationLocales": data.get("projectTranslationLocales", []),
        "vertical": vertical, "projectTranslation": data.get("projectTranslation", False),
        "trees": trees, "setups": setups,
        "patchLabel": data.get("patchLabel"), "leagueLabel": data.get("leagueLabel"),
        **({"rate": rate} if rate else {}),
        "income": [facts[key] for key in income],
        "highlights": [facts[key] for key in guide_ids],
        "cautions": [facts[ref] for ref in modules["cautions"]],
        "economy": estimate(data["economy"]),
    }
