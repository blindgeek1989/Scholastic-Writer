# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

"""Look up a source by DOI (Crossref) or ISBN (Open Library) and turn the
answer into Scholastic Writing field values.

parse_* functions are pure and tested offline. lookup() does the network call
and is meant to run on a background thread.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

USER_AGENT = "ScholasticWriting/0.3 (https://github.com/blindgeek1989/Scholastic-Writer)"
TIMEOUT = 12


class LookupError_(Exception):
	"""A lookup failed. The message is plain language for the user."""


def classify(query: str) -> tuple[str, str]:
	"""Return ("doi", value) or ("isbn", value). Raises LookupError_ if neither."""
	q = query.strip()
	m = re.search(r"10\.\d{4,9}/\S+", q)
	if m:
		return "doi", m.group(0).rstrip(".,;")
	digits = re.sub(r"[^0-9Xx]", "", q)
	if len(digits) in (10, 13) and re.fullmatch(r"\d{9}[\dXx]|\d{13}", digits):
		return "isbn", digits.upper()
	raise LookupError_("That doesn't look like a DOI or an ISBN. A DOI starts with 10. and has a slash, like 10.1037/abc123. An ISBN has 10 or 13 digits.")


def _names(people: list[dict]) -> str:
	lines = []
	for p in people or []:
		if p.get("family"):
			lines.append(f"{p['family']}, {p.get('given', '')}".strip().rstrip(","))
		elif p.get("name"):
			lines.append(p["name"])
	return "\n".join(lines)


def _date(msg: dict) -> str:
	for key in ("published-print", "published-online", "published", "issued", "created"):
		parts = (msg.get(key) or {}).get("date-parts") or []
		if parts and parts[0] and parts[0][0]:
			return "-".join(f"{int(x):02d}" if i else str(int(x)) for i, x in enumerate(parts[0][:3]))
	return ""


def _first(value) -> str:
	if isinstance(value, list):
		return str(value[0]) if value else ""
	return str(value or "")


def parse_crossref(data: dict) -> tuple[str, dict[str, str]]:
	"""Crossref /works/{doi} response to (source_type, values)."""
	msg = data.get("message", data)
	kind = msg.get("type", "")
	title = _first(msg.get("title"))
	subtitle = _first(msg.get("subtitle"))
	if subtitle and subtitle.lower() not in title.lower():
		title = f"{title}: {subtitle}"
	values = {
		"authors": _names(msg.get("author")),
		"date": _date(msg),
		"title": re.sub(r"\s+", " ", title).strip(),
		"doi": msg.get("DOI", ""),
	}
	if kind == "book-chapter":
		values.update({
			"container": _first(msg.get("container-title")),
			"editors": _names(msg.get("editor")),
			"pages": msg.get("page", ""),
			"publisher": msg.get("publisher", ""),
			"place": msg.get("publisher-location", ""),
		})
		return "chapter", values
	if kind in ("book", "monograph", "edited-book", "reference-book"):
		values.update({
			"publisher": msg.get("publisher", ""),
			"place": msg.get("publisher-location", ""),
			"edition": str(msg.get("edition-number", "") or ""),
		})
		return "book", values
	if kind == "report":
		values.update({"publisher": msg.get("publisher", ""), "url": msg.get("URL", "")})
		return "report", values
	if kind == "dissertation":
		inst = msg.get("institution") or []
		values.update({"publisher": inst[0].get("name", "") if inst else msg.get("publisher", ""), "thesis_type": "Doctoral dissertation"})
		return "thesis", values
	values.update({
		"container": _first(msg.get("container-title")),
		"volume": msg.get("volume", ""),
		"issue": msg.get("issue", ""),
		"pages": msg.get("page", ""),
	})
	return "journal", values


def _invert(name: str) -> str:
	"""Open Library gives "Jane A. Smith". Fields want "Smith, Jane A."."""
	name = name.strip()
	if "," in name or " " not in name:
		return name
	first, last = name.rsplit(" ", 1)
	return f"{last}, {first}"


def parse_openlibrary(data: dict, isbn: str) -> tuple[str, dict[str, str]]:
	"""Open Library /api/books?jscmd=data response to (source_type, values)."""
	book = data.get(f"ISBN:{isbn}") or (next(iter(data.values())) if data else None)
	if not book:
		raise LookupError_(f"No book was found for ISBN {isbn}.")
	title = book.get("title", "")
	if book.get("subtitle"):
		title = f"{title}: {book['subtitle']}"
	year = ""
	m = re.search(r"(1[5-9]\d\d|20\d\d)", book.get("publish_date", ""))
	if m:
		year = m.group(1)
	return "book", {
		"authors": "\n".join(_invert(a.get("name", "")) for a in book.get("authors", [])),
		"date": year,
		"title": title,
		"publisher": _first([p.get("name", "") for p in book.get("publishers", [])]),
		"place": _first([p.get("name", "") for p in book.get("publish_places", [])]),
	}


def _get_json(url: str) -> dict:
	req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
	try:
		with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
			return json.loads(resp.read().decode("utf-8"))
	except urllib.error.HTTPError as e:
		if e.code == 404:
			raise LookupError_("Nothing was found for that number. Check it and try again.") from e
		raise LookupError_(f"The lookup service answered with an error ({e.code}). Try again in a moment.") from e
	except (urllib.error.URLError, TimeoutError, OSError) as e:
		raise LookupError_("Couldn't reach the lookup service. Check your internet connection and try again.") from e
	except ValueError as e:
		raise LookupError_("The lookup service sent an answer that couldn't be read.") from e


def lookup(query: str) -> tuple[str, dict[str, str]]:
	"""Blocking network lookup. Returns (source_type, values)."""
	kind, value = classify(query)
	if kind == "doi":
		return parse_crossref(_get_json("https://api.crossref.org/works/" + urllib.parse.quote(value, safe="/:")))
	data = _get_json(f"https://openlibrary.org/api/books?bibkeys=ISBN:{value}&format=json&jscmd=data")
	return parse_openlibrary(data, value)
