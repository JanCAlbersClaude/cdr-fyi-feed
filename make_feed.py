#!/usr/bin/env python3
"""Build an RSS 2.0 feed (docs/feed.xml) from https://www.cdr.fyi/blog.

Unofficial, excerpts only: each item links to the full article. It reads the post data embedded in the blog's listing page, so it
needs one request, and will stop working if the site changes how it renders.
"""
import json
import re
import textwrap
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path

BLOG = "https://www.cdr.fyi/blog"
OUT = Path(__file__).parent / "docs" / "feed.xml"


def fetch(attempts=4):
    """Fetch the listing page, retrying transient network and server errors."""
    req = urllib.request.Request(BLOG, headers={"User-Agent": "personal-rss-builder/1.0"})
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                return res.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
            client_error = isinstance(err, urllib.error.HTTPError) and 400 <= err.code < 500 and err.code != 429
            if client_error or attempt == attempts:
                raise
            wait = 15 * 2 ** (attempt - 1)
            print(f"Fetch failed ({err}); retrying in {wait}s")
            time.sleep(wait)


def payload(page):
    """Join the Next.js data chunks embedded in the page."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,(".*?")\]\)</script>', page, re.S)
    return "".join(json.loads(c) for c in chunks)


def rows(data):
    """Split the payload into id -> value. Text rows are length-prefixed (bytes)."""
    raw, pos, out = data.encode(), 0, {}
    text_row = re.compile(rb"T([0-9a-f]+),")
    while pos < len(raw):
        colon = raw.index(b":", pos)
        key, pos = raw[pos:colon].decode(), colon + 1
        match = text_row.match(raw, pos)
        if match:
            end = match.end() + int(match[1], 16)
            out[key], pos = raw[match.end():end].decode(), end
        else:
            end = raw.find(b"\n", pos)
            end = len(raw) if end < 0 else end
            out[key], pos = raw[pos:end].decode(), end + 1
    return out


def posts(data):
    table, decoder, found = rows(data), json.JSONDecoder(), {}
    for match in re.finditer(r'\{"_createdAt"', data):
        try:
            obj, _ = decoder.raw_decode(data, match.start())
        except ValueError:
            continue
        if obj.get("_type") == "post" and obj.get("publishedAt"):
            body = obj.get("bodyText") or ""
            if re.fullmatch(r"\$[0-9a-f]+", body):
                obj["bodyText"] = table[body[1:]]
            found[obj["_id"]] = obj
    return sorted(found.values(), key=lambda o: o["publishedAt"], reverse=True)


def clean(text):
    """Drop characters that XML 1.0 does not allow."""
    return re.sub("[^\t\n\r\x20-퟿-�\U00010000-\U0010ffff]", "", text)


def when(stamp):
    return format_datetime(datetime.fromisoformat(stamp.replace("Z", "+00:00")))


def build(items):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")

    def add(parent, tag, text):
        ET.SubElement(parent, tag).text = clean(text)

    add(channel, "title", "CDR.fyi Blog (unofficial feed)")
    add(channel, "link", BLOG)
    add(channel, "description", "Unofficial excerpts of posts on the CDR.fyi blog")
    add(channel, "lastBuildDate", when(items[0]["publishedAt"]))
    for post in items:
        url = f"{BLOG}/{post['slug']['current']}"
        item = ET.SubElement(channel, "item")
        add(item, "title", post["title"])
        add(item, "link", url)
        add(item, "guid", url)
        add(item, "pubDate", when(post["publishedAt"]))
        for category in post.get("categories") or []:
            if category and category.get("title"):
                add(item, "category", category["title"])
        excerpt = textwrap.shorten(post.get("bodyText") or "", width=300, placeholder=" …")
        add(item, "description", excerpt)
    return ET.ElementTree(rss)


if __name__ == "__main__":
    items = posts(payload(fetch()))
    if not items:
        raise SystemExit("No posts found; the page format has probably changed.")
    tree = build(items)
    ET.indent(tree)
    OUT.parent.mkdir(exist_ok=True)
    tree.write(OUT, encoding="utf-8", xml_declaration=True)
    print(f"Wrote {len(items)} posts to {OUT} (newest: {items[0]['publishedAt'][:10]})")
