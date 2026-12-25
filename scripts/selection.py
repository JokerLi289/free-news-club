"""Shared canonical URL comparison for the homepage and archive dashboard."""
import json
import os
import re
from datetime import date
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def valid_link(url):
    try:
        p = urlsplit(url)
        return p.scheme.lower() in ("http", "https") and bool(p.hostname) and not p.username
    except (ValueError, TypeError, AttributeError):
        return False


def link_key(url):
    p = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid")]
    return urlunsplit(("", p.netloc.lower(), p.path or "/", urlencode(sorted(query)), ""))


def prior_selection_from_folder(data, day):
    try:
        dates = sorted((f[:-5] for f in os.listdir(data)
                        if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", f) and f[:-5] < day), reverse=True)
    except OSError:
        return None, set()
    for candidate in dates:
        try:
            date.fromisoformat(candidate)
            with open(os.path.join(data, candidate + ".json"), encoding="utf-8") as file:
                doc = json.load(file)
            if not isinstance(doc, dict) or ("generated_at" in doc and str(doc["generated_at"])[:10] != candidate):
                continue
            rows = doc["items"]
            if not isinstance(rows, list):
                continue
            keys = {link_key(row["link"]) for row in rows if isinstance(row, dict) and valid_link(row.get("link", ""))}
            if keys:
                return candidate, keys
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    return None, set()


def prior_selection(root, day):
    return prior_selection_from_folder(os.path.join(root, "data"), day)


def new_selection_keys(items, comparison):
    prior_day, prior_keys = comparison or (None, set())
    return {link_key(it["link"]) for it in items
            if prior_day and isinstance(it, dict) and valid_link(it.get("link", ""))
            and not it.get("cached") and link_key(it["link"]) not in prior_keys}
