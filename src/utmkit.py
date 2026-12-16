"""utmkit: build, check and audit UTM campaign links so analytics stay clean.

One mistyped utm_source splits a campaign into two rows in every report.
utmkit builds links one consistent way and finds the ones that are not.
Standard library only.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

__version__ = "0.1.0"

REQUIRED = ("utm_source", "utm_medium", "utm_campaign")
OPTIONAL = ("utm_term", "utm_content", "utm_id")
KNOWN = REQUIRED + OPTIONAL

# Mediums analytics tools group into their default channels. Anything else lands in "Other".
MEDIUMS = {"email", "cpc", "ppc", "paid-social", "social", "organic", "referral", "display", "affiliate", "sms", "push", "video", "audio", "qr", "print"}

URL = re.compile(r"https?://[^\s\"'<>)\]]+")


class LinkError(ValueError):
    """The link or value cannot be used. The message says why."""


def slug(value: str) -> str:
    """One spelling for every value: lower case, words joined by hyphens."""
    return re.sub(r"[^a-z0-9.]+", "-", value.strip().lower()).strip("-")


def build(url: str, source: str, medium: str, campaign: str, term: str = "", content: str = "", ident: str = "") -> str:
    """Add UTM parameters to a URL, replacing any it already has and keeping everything else."""
    parts = urlsplit(url if "://" in url else f"https://{url}")
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise LinkError(f"{url!r} is not a web address")
    values = {"utm_source": source, "utm_medium": medium, "utm_campaign": campaign, "utm_term": term, "utm_content": content, "utm_id": ident}
    tags = []
    for key in KNOWN:
        cleaned = slug(values[key])
        if key in REQUIRED and not cleaned:
            raise LinkError(f"{key[4:]} is required")
        if cleaned:
            tags.append((key, cleaned))
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not k.lower().startswith("utm_")]
    return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", urlencode(kept + tags), parts.fragment))


def check(url: str) -> list[str]:
    """Every problem with one link's UTM parameters. An empty list means it is fine."""
    parts = urlsplit(url)
    pairs = [(k.lower(), v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower().startswith("utm_")]
    if not pairs:
        return ["no UTM parameters"]
    problems = []
    seen: dict[str, str] = {}
    for key, value in pairs:
        if key not in KNOWN:
            problems.append(f"{key} is not a UTM parameter analytics tools read")
        elif key in seen:
            problems.append(f"{key} appears twice ({seen[key]!r} and {value!r})")
        elif not value.strip():
            problems.append(f"{key} is empty")
        elif value != slug(value):
            problems.append(f"{key}={value!r} should be {slug(value)!r}")
        seen.setdefault(key, value)
    problems += [f"{key} is missing" for key in REQUIRED if key not in seen]
    medium = slug(seen.get("utm_medium", ""))
    if medium and medium not in MEDIUMS:
        problems.append(f"utm_medium={medium!r} is not a standard medium; reports will file it under Other")
    if parts.fragment and "utm_" in parts.fragment:
        problems.append("UTM parameters are after the # and will be ignored")
    return problems


def audit(urls: list[str]) -> list[str]:
    """Find values that are one thing spelled several ways across a set of links."""
    spellings: dict[tuple[str, str], set[str]] = defaultdict(set)
    for url in urls:
        for key, value in parse_qsl(urlsplit(url).query):
            if key.lower() in KNOWN and value.strip():
                spellings[(key.lower(), slug(value).replace("-", "").replace(".", ""))].add(value)
    findings = []
    for (key, _), variants in sorted(spellings.items()):
        if len(variants) > 1:
            findings.append(f"{key}: {', '.join(sorted(variants))} look like one value written {len(variants)} ways")
    return findings


def links_in(text: str) -> list[str]:
    """Every web address in a piece of text, in order, without repeats."""
    return list(dict.fromkeys(match.rstrip(".,;") for match in URL.findall(text)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="utmkit", description="Build, check and audit UTM campaign links.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    b = commands.add_parser("build", help="add UTM parameters to a link")
    b.add_argument("url")
    b.add_argument("-s", "--source", required=True, help="where the visitor comes from, e.g. newsletter")
    b.add_argument("-m", "--medium", required=True, help="the kind of traffic, e.g. email")
    b.add_argument("-c", "--campaign", required=True, help="the campaign name, e.g. spring-sale")
    b.add_argument("--term", default="")
    b.add_argument("--content", default="")
    b.add_argument("--id", default="")

    c = commands.add_parser("check", help="find problems in links; exit 1 if there are any")
    c.add_argument("links", nargs="+", help="links, or files of any kind that contain links (HTML, CSV, text)")
    c.add_argument("--only-tagged", action="store_true", help="ignore links that have no UTM parameters at all")
    args = parser.parse_args(argv)

    if args.command == "build":
        try:
            print(build(args.url, args.source, args.medium, args.campaign, args.term, args.content, args.id))
        except LinkError as exc:
            print(f"utmkit: {exc}", file=sys.stderr)
            return 2
        medium = slug(args.medium)
        if medium not in MEDIUMS:
            print(f"utmkit: note: {medium!r} is not a standard medium; reports will file it under Other", file=sys.stderr)
        return 0

    urls: list[str] = []
    for item in args.links:
        if URL.fullmatch(item):
            urls.append(item)
            continue
        try:
            urls += links_in(Path(item).read_text(encoding="utf-8", errors="replace"))
        except OSError as exc:
            print(f"utmkit: {exc}", file=sys.stderr)
            return 2
    bad = 0
    for url in urls:
        problems = check(url)
        if args.only_tagged and problems == ["no UTM parameters"]:
            continue
        if problems:
            bad += 1
            print(url)
            for problem in problems:
                print(f"  - {problem}")
    findings = audit(urls)
    if findings:
        print("Inconsistent naming:")
        for finding in findings:
            print(f"  - {finding}")
    print(f"{len(urls)} links checked, {bad} with problems, {len(findings)} naming conflicts", file=sys.stderr)
    return 1 if bad or findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
