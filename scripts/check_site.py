#!/usr/bin/env python3
"""Checks the static site: internal links, anchors and food counts.

Usage:
  python3 scripts/check_site.py                 # links and anchors (app/ optional)
  python3 scripts/check_site.py --require-app   # app/ must exist (after the web build)
  python3 scripts/check_site.py --nutriai PATH  # food counts must match PATH/lib/data/food_database.dart
"""
import argparse
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["index.html", "es/index.html", "privacy.html"]
LANDING_PAGES = ["index.html", "es/index.html"]


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()
        self.counts = {}
        self._count_category = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        for name in ("href", "src"):
            if attrs.get(name) and tag in ("a", "link", "img", "script"):
                self.links.append(attrs[name])
        self._count_category = attrs.get("data-food-category")

    def handle_data(self, data):
        if self._count_category:
            match = re.match(r"\s*(\d+)", data)
            if match:
                self.counts[self._count_category] = int(match.group(1))
            self._count_category = None


def parse(page):
    parser = PageParser()
    parser.feed((ROOT / page).read_text(encoding="utf-8"))
    return parser


def check_links(page, parser, require_app):
    errors = []
    base = (ROOT / page).parent
    for link in parser.links:
        parts = urlsplit(link)
        if parts.scheme or link.startswith("//") or link.startswith("mailto:"):
            continue
        if not parts.path:
            if parts.fragment and parts.fragment not in parser.ids:
                errors.append(f"{page}: missing anchor #{parts.fragment}")
            continue
        target = (base / parts.path).resolve()
        if parts.path.endswith("/"):
            target = target / "index.html"
        relative = target.relative_to(ROOT).as_posix()
        if relative.startswith("app/") and not require_app:
            continue
        if not target.is_file():
            errors.append(f"{page}: broken link {link} -> {relative}")
    return errors


def check_food_counts(nutriai):
    database = Path(nutriai) / "lib" / "data" / "food_database.dart"
    real = Counter(re.findall(r"category:\s*FoodCategory\.(\w+)", database.read_text(encoding="utf-8")))
    errors = []
    total = sum(real.values())
    if total < 100:
        errors.append(f"the site says 100+ foods but nutriAI has {total}")
    for page in LANDING_PAGES:
        shown = parse(page).counts
        if set(shown) != set(real):
            errors.append(f"{page}: food categories {sorted(shown)} != nutriAI {sorted(real)}")
        for category, count in real.items():
            if shown.get(category) not in (None, count):
                errors.append(f"{page}: {category} shows {shown[category]}, nutriAI has {count}")
    print(f"nutriAI foods: {total} {dict(real)}")
    return errors


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--require-app", action="store_true")
    args.add_argument("--nutriai")
    options = args.parse_args()

    errors = []
    for page in PAGES:
        errors += check_links(page, parse(page), options.require_app)
    if options.nutriai:
        errors += check_food_counts(options.nutriai)
    for error in errors:
        print(f"ERROR {error}")
    if errors:
        return 1
    print("Site checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
