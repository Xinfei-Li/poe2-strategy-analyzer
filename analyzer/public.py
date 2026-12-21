from .contract import LANGUAGES, registry_for, SETUPS, require
from .economy import estimate


def select_languages(value, languages):
    if isinstance(value, list):
        return [select_languages(item, languages) for item in value]
    if isinstance(value, dict):
        if set(LANGUAGES) <= set(value) and all(isinstance(v, str) for v in value.values()):
            return {lang: value[lang] for lang in languages}
        return {k: item if k == "values" else select_languages(item, languages) for k, item in value.items()}
    return value


def atlas_diagram(graph, selections):
    """Preserve registry geometry and assign matching map and legend numbers."""
    nodes = [
        {"id": node["id"], "selected": node["id"] in selections,
         **{key: node[key] for key in ("x", "y", "major") if key in node},
         "label": {lang: node["label"].get(lang, "") for lang in LANGUAGES}}
        for node in graph["nodes"]
    ]
    if graph["kind"] == "rune":
        return {"slots": nodes}

    nodes.sort(key=lambda node: (node["y"], node["x"]))
    legend = [node for node in nodes if node.get("major") or node["selected"]]
    for number, node in enumerate(legend, 1):
        node["number"] = number

    x, y = graph["origin"]
    nodes.append({"id": graph["start"], "x": x, "y": y, "selected": True, "start": True})
    bounds = []
    for axis in ("x", "y"):
        coords = [node[axis] for node in nodes]
        bounds.append((min(coords) - 135, max(coords) - min(coords) + 270))
    (left, width), (top, height) = bounds
    return {"points": nodes, "edges": graph["edges"], "legend": legend,
            "viewBox": f"{left} {top} {width} {height}"}


def public_strategy(data):
    """Build the rendering DTO. Source URLs and evidence are intentionally absent."""
    registry = registry_for(data)
    facts = {fact["id"]: {"text": fact["text"], "provenance": fact["provenance"]}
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
                continue
            labels = {node["id"]: {lang: node["label"].get(lang, "") for lang in LANGUAGES}
                      for node in graph["nodes"]}
            trees.append({
                "kind": tree["kind"], "mechanic": graph["label"], "status": tree["status"],
                "tags": tags(refs), "activity": tree.get("activity"), "condition": tree.get("condition"),
                "diagram": atlas_diagram(graph, selections),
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

    setups = {
        key: {"status": modules[key]["status"], "facts": [facts[ref] for ref in modules[key]["factIds"]]}
        for key in SETUPS
    }
    setups["tablets"]["labels"] = [
        registry["tabletIds"][key] for key in modules["tablets"].get("tabletIds", [])
    ]
    return {
        "schemaVersion": data["schemaVersion"], "demo": data["demo"], "title": data["title"],
        "author": data["attribution"]["author"], "sourcePublishedAt": data["sourcePublishedAt"],
        "generatedAt": data["generatedAt"], "strategyType": data["strategyType"],
        "registryVersion": data["game"]["registryVersion"], "game": registry["display"],
        "reviewStatus": data["review"]["humanStatus"],
        "master": {
            "status": master["status"], "tags": tags(master["factIds"]),
            "facts": [facts[ref] for ref in master["factIds"]],
            "options": [{"label": registry["masters"][option], "selected": option in master["selectedIds"]}
                        for option in registry["masters"] if option in master["optionIds"]],
        },
        "vertical": vertical, "projectTranslation": data.get("projectTranslation", False),
        "trees": trees, "setups": setups,
        "highlights": [facts[ref] for ref in modules["highlights"]],
        "cautions": [facts[ref] for ref in modules["cautions"]],
        "economy": estimate(data["economy"]),
    }
