"""Local evidence review, bound to the exact content inspected by the reviewer."""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from html import escape
import json
import re

from .contract import require


def strategy_json(value, *, sort=False):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        keys = sorted(value) if sort else value
        return "{" + ", ".join(json.dumps(k) + ": " + strategy_json(value[k], sort=sort)
                                for k in keys) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(strategy_json(item, sort=sort) for item in value) + "]"
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def digest(data):
    content = {key: value for key, value in data.items() if key != "review"}
    return sha256(strategy_json(content, sort=True).encode("utf8")).hexdigest()


def pending(mode):
    return dict(mode=mode, humanStatus="not_reviewed", reviewer=None, reviewedAt=None, dataHash=None)


def effective_review(data):
    review = data.get("review", pending("auto"))
    require(isinstance(review, dict) and review.get("mode") in ("auto", "manual"),
            "invalid_review_mode")
    mode = review["mode"]
    if review == pending(mode):
        return review
    require(mode == "manual" and review.get("humanStatus") in ("approved", "rejected")
            and isinstance(review.get("reviewer"), str) and review["reviewer"].strip()
            and isinstance(review.get("dataHash"), str) and re.fullmatch("[0-9a-f]{64}", review["dataHash"]),
            "review: human_review_unverifiable")
    try:
        when = datetime.fromisoformat(review["reviewedAt"])
        require(when.utcoffset() is not None, "invalid_review_time")
    except (KeyError, TypeError, ValueError):
        require(False, "invalid_review_time")
    return review if review["dataHash"] == digest(data) else pending(mode)


def publication_status(data):
    review = effective_review(data)
    require(review["mode"] == "auto" or review["humanStatus"] == "approved", "manual_review_pending")
    return review["humanStatus"]


def review_page(data, previous=None):
    sections = ["<!doctype html><meta charset=utf-8>",
                """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">""",
                "<style>body{max-width:80rem;margin:2rem auto;font:1rem system-ui}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eee;padding:1rem}</style>",
                "<title>Private evidence review</title><h1>Private evidence review</h1>",
                "<p>Content SHA-256 <code>" + digest(data) + "</code></p>",
                "<p>Review status: " + effective_review(data)["humanStatus"] + "</p>"]
    if previous is not None:
        sections.append("<h2>Changes since " + digest(previous) + "</h2>")
        for key in sorted(set(data) | set(previous)):
            if previous.get(key) != data.get(key):
                sections.append("<h3>" + escape(key) + " (previous)</h3><pre>" +
                                escape(strategy_json(previous.get(key))) + "</pre>")
    for key, value in data.items():
        sections.append("<h2>" + escape(key) + "</h2>")
        rows = value if isinstance(value, list) else [value]
        sections.extend("<pre>" + escape(strategy_json(row)) + "</pre>" for row in rows)
    return "\n".join(sections)


def decide(data, expected_hash, reviewer, decision):
    require(digest(data) == expected_hash, "review_content_changed")
    require(reviewer.strip(), "missing_reviewer")
    return {**data, "review": dict(mode="manual", humanStatus=decision, reviewer=reviewer.strip(),
                                   reviewedAt=datetime.now(timezone.utc).isoformat(), dataHash=expected_hash)}
