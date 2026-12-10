from .contract import LANGUAGES, REGISTRY, SETUPS, require
from .economy import estimate


def select_languages(value, languages):
    if isinstance(value, list):
        return [select_languages(item, languages) for item in value]
    if isinstance(value, dict):
        if set(value) == set(LANGUAGES):
            return {lang: value[lang] for lang in languages}
        return {k: item if k == "values" else select_languages(item, languages) for k, item in value.items()}
    return value


def public_strategy(data):
    """Build the rendering DTO. Source URLs and evidence are intentionally absent."""
    facts = {fact["id"]: {"text": fact["text"], "provenance": fact["provenance"]}
             for fact in data["facts"]}
    modules = data["modules"]
    for group in ("display", "masters", "mechanics"):
        for key, labels in REGISTRY[group].items():
            for language in LANGUAGES:
                text = labels.get(language)
                require(isinstance(text, str) and text.strip(),
                        f"missing_translation (registry.{group}.{key}.{language})")

    def tags(refs):
        return list(dict.fromkeys(facts[ref]["provenance"] for ref in refs))

    master = modules["master"]
    trees = []
    for tree in modules["trees"]:
        graph = REGISTRY["trees"].get(tree["treeId"])
        selections = {entry["nodeId"]: entry for entry in tree["selections"]}
        refs = tree["factIds"] + [entry["factId"] for entry in selections.values()]
        mechanic = tree["mechanicId"]
        name = REGISTRY["mechanics"].get(mechanic)
        if name is None and mechanic is not None:
            name = dict.fromkeys(LANGUAGES, mechanic)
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
    for mechanic in data["mechanics"]:
        if mechanic not in described:
            name = REGISTRY["mechanics"].get(mechanic, dict.fromkeys(LANGUAGES, mechanic))
            trees.append({"kind": "mechanic", "mechanic": name, "status": "not_provided",
                          "tags": [], "nodes": [], "edges": []})

    setups = {
        key: {"status": modules[key]["status"], "facts": [facts[ref] for ref in modules[key]["factIds"]]}
        for key in SETUPS
    }
    return {
        "schemaVersion": data["schemaVersion"], "demo": data["demo"], "title": data["title"],
        "author": data["attribution"]["author"], "sourcePublishedAt": data["sourcePublishedAt"],
        "generatedAt": data["generatedAt"], "strategyType": data["strategyType"],
        "registryVersion": REGISTRY["context"]["registryVersion"], "game": REGISTRY["display"],
        "reviewStatus": data["review"]["humanStatus"],
        "master": {
            "status": master["status"], "tags": tags(master["factIds"]),
            "facts": [facts[ref] for ref in master["factIds"]],
            "options": [{"label": REGISTRY["masters"][option], "selected": option in master["selectedIds"]}
                        for option in REGISTRY["masters"] if option in master["optionIds"]],
        },
        "trees": trees, "setups": setups,
        "highlights": [facts[ref] for ref in modules["highlights"]],
        "cautions": [facts[ref] for ref in modules["cautions"]],
        "economy": estimate(data["economy"]),
    }
