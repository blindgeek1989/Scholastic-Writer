# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

# Scholastic Writing citation engine.
# Pure Python with no NVDA or wx imports, so it is tested on its own and
# shared by the NVDA add-on and the standalone app.
#
# Every citation is a list of Parts. Each Part knows its text, its
# formatting (italic, bold, superscript), and a plain-language rule that
# explains how to write that piece by hand.

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Styles and categories
# ---------------------------------------------------------------------------

STYLES = [
	("apa7", "APA, 7th edition"),
	("mla9", "MLA, 9th edition"),
	("chicago18", "Chicago, 18th edition, notes and bibliography"),
	("turabian9", "Turabian, 9th edition, notes and bibliography"),
	("asa7", "ASA, 7th edition"),
	("harvard", "Harvard, Cite Them Right"),
	("ama11", "AMA, 11th edition"),
	("ieee", "IEEE"),
	("acs", "ACS, American Chemical Society"),
	("cse9", "CSE, 9th edition, citation-sequence"),
]
STYLE_LABELS = dict(STYLES)

CATEGORIES = [
	("all", "All styles", [k for k, _ in STYLES]),
	("humanities", "Humanities: English, history, philosophy, arts", ["mla9", "chicago18", "turabian9"]),
	("social", "Social sciences: psychology, education, sociology", ["apa7", "asa7", "chicago18", "harvard"]),
	("business", "Business and general use", ["apa7", "harvard"]),
	("health", "Health: medicine, nursing, public health", ["ama11", "apa7"]),
	("science", "Natural sciences: chemistry, biology", ["acs", "cse9"]),
	("engineering", "Engineering and computer science", ["ieee"]),
]


def styles_in_category(category_key: str) -> list[tuple[str, str]]:
	for key, _label, styles in CATEGORIES:
		if key == category_key:
			return [(s, STYLE_LABELS[s]) for s in styles]
	return list(STYLES)


SOURCE_TYPES = [
	("book", "Book"),
	("journal", "Journal article"),
	("website", "Web page"),
]


@dataclass(frozen=True)
class FieldSpec:
	key: str
	label: str
	hint: str = ""
	required: bool = False
	multiline: bool = False


AUTHORS_HINT = (
	"One author per line, last name first, then a comma, then first and middle names. "
	"Example: Smith, Jane Ann. For an organization, type its name with no comma."
)
DATE_HINT = "Year, or year-month-day. Examples: 2021, or 2021-03-15"
PAGE_HINT = "Optional. Page or pages you quoted, for the in-text citation or note. Example: 45, or 45-47"
DOI_HINT = "Optional. DOI or web address. Example: 10.1037/abc0000123"

FIELD_SPECS: dict[str, list[FieldSpec]] = {
	"book": [
		FieldSpec("authors", "Authors", AUTHORS_HINT, required=True, multiline=True),
		FieldSpec("date", "Year published", DATE_HINT, required=True),
		FieldSpec("title", "Book title", "Include any subtitle after a colon.", required=True),
		FieldSpec("edition", "Edition", "Optional. Leave blank for a first edition. Example: 2"),
		FieldSpec("publisher", "Publisher", "Example: Oxford University Press", required=True),
		FieldSpec("place", "Place of publication", "Optional. City, and state if needed. Turabian, ASA, IEEE, ACS, and CSE use it. Example: New York"),
		FieldSpec("doi", "DOI or URL", DOI_HINT),
		FieldSpec("cite_page", "Page cited", PAGE_HINT),
	],
	"journal": [
		FieldSpec("authors", "Authors", AUTHORS_HINT, required=True, multiline=True),
		FieldSpec("date", "Year published", DATE_HINT, required=True),
		FieldSpec("title", "Article title", "Include any subtitle after a colon.", required=True),
		FieldSpec("container", "Journal name", "Example: Journal of Visual Impairment and Blindness", required=True),
		FieldSpec("volume", "Volume", "Example: 114", required=True),
		FieldSpec("issue", "Issue", "Optional. Example: 3"),
		FieldSpec("pages", "Article page range", "Example: 201-215", required=True),
		FieldSpec("doi", "DOI or URL", DOI_HINT),
		FieldSpec("cite_page", "Page cited", PAGE_HINT),
	],
	"website": [
		FieldSpec("authors", "Authors", "Optional. " + AUTHORS_HINT, multiline=True),
		FieldSpec("date", "Date published", "Optional. " + DATE_HINT),
		FieldSpec("title", "Page title", "Title of the specific page or article.", required=True),
		FieldSpec("container", "Website name", "Example: American Foundation for the Blind", required=True),
		FieldSpec("url", "URL", "Full web address, starting with https://", required=True),
		FieldSpec("accessed", "Date you accessed it", "Optional, but recommended. Several styles ask for it. " + DATE_HINT),
	],
}


class CitationError(ValueError):
	"""Raised when input is missing or malformed. field_key names the field to fix."""

	def __init__(self, field_key: str, message: str):
		super().__init__(message)
		self.field_key = field_key


@dataclass
class Part:
	"""One piece of a citation. note explains the rule for writing it by hand."""

	text: str
	italic: bool = False
	name: str = ""
	note: str = ""
	bold: bool = False
	sup: bool = False


@dataclass
class Output:
	key: str
	label: str
	parts: list[Part]
	tips: list[str] = field(default_factory=list)

	def _lead(self) -> int:
		full = "".join(p.text for p in self.parts)
		return len(full) - len(full.lstrip())

	def plain(self) -> str:
		return "".join(p.text for p in self.parts).strip()

	def html(self) -> str:
		out = []
		for p in self.parts:
			t = html.escape(p.text)
			if p.italic:
				t = f"<i>{t}</i>"
			if p.bold:
				t = f"<b>{t}</b>"
			if p.sup:
				t = f"<sup>{t}</sup>"
			out.append(t)
		return "".join(out).strip()

	def format_ranges(self) -> list[tuple[int, int, Part]]:
		"""(start, end, part) in plain() for every formatted part."""
		ranges = []
		pos = -self._lead()
		for p in self.parts:
			start = pos
			pos += len(p.text)
			if (p.italic or p.bold or p.sup) and p.text.strip():
				ranges.append((max(start, 0), pos, p))
		return ranges

	def italic_ranges(self) -> list[tuple[int, int]]:
		return [(s, e) for s, e, p in self.format_ranges() if p.italic]

	def words(self, attr: str) -> list[str]:
		return [p.text.strip() for p in self.parts if getattr(p, attr) and p.text.strip()]

	def italic_words(self) -> list[str]:
		return self.words("italic")

	def explain(self) -> str:
		lines = [f"{self.label}, piece by piece:"]
		n = 0
		for p in self.parts:
			if not p.note:
				continue
			n += 1
			heading = p.name or "Next piece"
			looks = [w for w, on in (("in italics", p.italic), ("in bold", p.bold), ("as superscript", p.sup)) if on]
			if looks:
				heading += ", " + " and ".join(looks)
			lines.append(f"{n}. {heading}. Text: {p.text.strip()}")
			lines.append(f"   {p.note}")
		italics = self.words("italic")
		lines.append(("Italic text in this citation: " + "; ".join(italics) + ".") if italics else "Nothing in this citation is italic.")
		bold = self.words("bold")
		if bold:
			lines.append("Bold text in this citation: " + "; ".join(bold) + ".")
		sup = self.words("sup")
		if sup:
			lines.append("Superscript text in this citation: " + "; ".join(sup) + ". Superscript means small and raised above the line. In Word, press Control+Shift+Equals to turn superscript on and off.")
		for tip in self.tips:
			lines.append("Tip: " + tip)
		return "\n".join(lines)


@dataclass
class Result:
	style: str
	source_type: str
	outputs: list[Output]

	def explain_all(self) -> str:
		return "\n\n".join(o.explain() for o in self.outputs)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

EN_DASH = "\u2013"
LQ, RQ = "\u201c", "\u201d"
LSQ, RSQ = "\u2018", "\u2019"
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
	"August", "September", "October", "November", "December"]
MLA_MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July",
	"Aug.", "Sept.", "Oct.", "Nov.", "Dec."]
IEEE_MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "Jun.", "Jul.",
	"Aug.", "Sep.", "Oct.", "Nov.", "Dec."]
CSE_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul",
	"Aug", "Sep", "Oct", "Nov", "Dec"]

NUMBER_TIP = "This style numbers sources in the order you first cite them. Change 1 to this source's number. If your list is already a Word numbered list, delete the number here."


@dataclass
class Name:
	last: str
	given: str = ""

	@property
	def is_org(self) -> bool:
		return not self.given

	def _letters(self) -> list[str]:
		out = []
		for token in self.given.split():
			if "-" in token:
				out.append("-".join(t[0].upper() for t in token.split("-") if t))
			else:
				out.append(token[0].upper())
		return out

	def initials(self, sep: str = " ") -> str:
		"""J. A. (sep=' ') or J.A. (sep=''). Hyphenated names keep the hyphen: J.-P."""
		return sep.join("-".join(c + "." for c in x.split("-")) for x in self._letters())

	def apa(self) -> str:
		return self.last if self.is_org else f"{self.last}, {self.initials()}"

	def harvard(self) -> str:
		return self.last if self.is_org else f"{self.last}, {self.initials(sep='')}"

	def ieee(self) -> str:
		return self.last if self.is_org else f"{self.initials()} {self.last}"

	def vancouver(self) -> str:
		"""AMA and CSE: Smith JA."""
		return self.last if self.is_org else f"{self.last} {''.join(self._letters())}"

	def inverted(self) -> str:
		return self.last if self.is_org else f"{self.last}, {self.given}"

	def natural(self) -> str:
		return self.last if self.is_org else f"{self.given} {self.last}"


def parse_authors(raw: str) -> list[Name]:
	names = []
	for line in (raw or "").splitlines():
		line = line.strip().rstrip(";")
		if not line:
			continue
		if "," in line:
			last, given = line.split(",", 1)
			names.append(Name(last.strip(), given.strip()))
		else:
			names.append(Name(line))
	return names


@dataclass
class DateValue:
	year: int
	month: int | None = None
	day: int | None = None

	def apa(self) -> str:
		s = str(self.year)
		if self.month:
			s += ", " + MONTHS[self.month - 1]
			if self.day:
				s += f" {self.day}"
		return s

	def mla(self) -> str:
		parts = []
		if self.day:
			parts.append(str(self.day))
		if self.month:
			parts.append(MLA_MONTHS[self.month - 1])
		parts.append(str(self.year))
		return " ".join(parts)

	def long_us(self) -> str:
		"""March 15, 2021 (Chicago, AMA, ASA)."""
		if self.month and self.day:
			return f"{MONTHS[self.month - 1]} {self.day}, {self.year}"
		if self.month:
			return f"{MONTHS[self.month - 1]} {self.year}"
		return str(self.year)

	chicago = long_us

	def long_uk(self) -> str:
		"""15 March 2021 (Harvard)."""
		parts = []
		if self.day:
			parts.append(str(self.day))
		if self.month:
			parts.append(MONTHS[self.month - 1])
		parts.append(str(self.year))
		return " ".join(parts)

	def ieee(self) -> str:
		if self.month and self.day:
			return f"{IEEE_MONTHS[self.month - 1]} {self.day}, {self.year}"
		if self.month:
			return f"{IEEE_MONTHS[self.month - 1]} {self.year}"
		return str(self.year)

	def cse(self) -> str:
		parts = [str(self.year)]
		if self.month:
			parts.append(CSE_MONTHS[self.month - 1])
			if self.day:
				parts.append(str(self.day))
		return " ".join(parts)

	def iso(self) -> str:
		s = f"{self.year:04d}"
		if self.month:
			s += f"-{self.month:02d}"
			if self.day:
				s += f"-{self.day:02d}"
		return s


def parse_date(raw: str, field_key: str) -> DateValue | None:
	raw = (raw or "").strip()
	if not raw:
		return None
	m = re.fullmatch(r"(\d{4})(?:[-/](\d{1,2})(?:[-/](\d{1,2}))?)?", raw)
	if not m:
		raise CitationError(field_key, f"The date \"{raw}\" is not in a format I understand. Type the year, or year-month-day, such as 2021-03-15.")
	year = int(m.group(1))
	month = int(m.group(2)) if m.group(2) else None
	day = int(m.group(3)) if m.group(3) else None
	if month is not None and not 1 <= month <= 12:
		raise CitationError(field_key, f"The month in \"{raw}\" must be between 1 and 12.")
	if day is not None and not 1 <= day <= 31:
		raise CitationError(field_key, f"The day in \"{raw}\" must be between 1 and 31.")
	return DateValue(year, month, day)


def end_with(text: str, mark: str) -> str:
	"""Add closing punctuation unless the text already ends with a mark that covers it."""
	text = text.rstrip()
	if not text:
		return text
	if text[-1] in "?!":
		return text
	if mark == "." and text[-1] == ".":
		return text
	return text + mark


def range_text(pages: str, dash: str) -> str:
	return re.sub(r"\s*[-\u2010-\u2015]+\s*", dash, pages.strip())


def is_range(pages: str) -> bool:
	return bool(re.search(r"[-\u2010-\u2015,]", pages))


def ordinal(raw: str) -> str:
	raw = raw.strip()
	m = re.match(r"(\d+)", raw)
	if not m:
		return raw
	n = int(m.group(1))
	if 10 <= n % 100 <= 20:
		suf = "th"
	else:
		suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
	return f"{n}{suf}"


def normalize_link(raw: str) -> str:
	raw = (raw or "").strip()
	if not raw:
		return ""
	doi = re.sub(r"^(doi:\s*|https?://(dx\.)?doi\.org/)", "", raw, flags=re.I)
	if doi.startswith("10."):
		return "https://doi.org/" + doi
	return raw


def bare_doi(link: str) -> str:
	"""10.xxxx/yyy from a doi.org link, or empty if the link is not a DOI."""
	if link.startswith("https://doi.org/"):
		return link[len("https://doi.org/"):]
	return ""


def strip_scheme(url: str) -> str:
	return re.sub(r"^https?://", "", url)


STOP_WORDS = {"a", "an", "the", "of", "in", "on", "and", "for", "to", "with", "at", "by"}


def short_title(title: str) -> str:
	"""Main title before any colon, cut to four words, never ending on a small word."""
	main = title.split(":")[0].strip()
	words = main.split()
	if len(words) <= 4:
		return main
	words = words[:4]
	while len(words) > 1 and words[-1].lower().strip(",") in STOP_WORDS:
		words.pop()
	return " ".join(words)


def series(items: list[str], conj: str = "and", oxford: bool = True) -> str:
	if len(items) == 1:
		return items[0]
	if len(items) == 2:
		return f"{items[0]} {conj} {items[1]}"
	return ", ".join(items[:-1]) + ("," if oxford else "") + f" {conj} " + items[-1]


# ---------------------------------------------------------------------------
# Input gathering and validation
# ---------------------------------------------------------------------------


@dataclass
class Source:
	authors: list[Name]
	date: DateValue | None
	title: str
	edition: str = ""
	publisher: str = ""
	place: str = ""
	container: str = ""
	volume: str = ""
	issue: str = ""
	pages: str = ""
	doi: str = ""
	url: str = ""
	accessed: DateValue | None = None
	cite_page: str = ""

	@property
	def year(self) -> str:
		return str(self.date.year) if self.date else ""


def read_source(source_type: str, values: dict[str, str]) -> Source:
	if source_type not in FIELD_SPECS:
		raise CitationError("", f"Unknown source type: {source_type}")
	v = {k: (values.get(k) or "").strip() for k in [f.key for f in FIELD_SPECS[source_type]]}
	for spec in FIELD_SPECS[source_type]:
		if spec.required and not v[spec.key]:
			raise CitationError(spec.key, f"{spec.label} is required.")
	return Source(
		authors=parse_authors(v.get("authors", "")),
		date=parse_date(v.get("date", ""), "date"),
		title=v.get("title", "").rstrip("."),
		edition=v.get("edition", ""),
		publisher=v.get("publisher", ""),
		place=v.get("place", ""),
		container=v.get("container", ""),
		volume=v.get("volume", ""),
		issue=v.get("issue", ""),
		pages=v.get("pages", ""),
		doi=normalize_link(v.get("doi", "")),
		url=v.get("url", ""),
		accessed=parse_date(v.get("accessed", ""), "accessed"),
		cite_page=v.get("cite_page", ""),
	)


SENTENCE_CASE = "Use sentence case for this title: capitalize only the first word, the first word after a colon, and proper nouns."
TITLE_CASE = "Use title case: capitalize the first word, the last word, and all major words."
ABBREV_NOTE = "This style uses the journal's official abbreviated name when it has one."


# ---------------------------------------------------------------------------
# APA 7
# ---------------------------------------------------------------------------


def apa_author_text(names: list[Name]) -> tuple[str, str]:
	f = [n.apa() for n in names]
	if len(f) == 1:
		text, rule = f[0], "Last name, a comma, then initials with a period after each."
	elif len(f) == 2:
		text = f"{f[0]}, & {f[1]}"
		rule = "Each author is last name, comma, initials. Two authors are joined with a comma and an ampersand (&)."
	elif len(f) <= 20:
		text = ", ".join(f[:-1]) + ", & " + f[-1]
		rule = "List every author, last name and initials, separated by commas, with an ampersand (&) before the last one."
	else:
		text = ", ".join(f[:19]) + ", . . . " + f[-1]
		rule = "With 21 or more authors, list the first 19, then three spaced periods, then the final author."
	if len(names) == 1 and names[0].is_org:
		rule = "An organization as author is written out in full, exactly as its name appears."
	return end_with(text, "."), rule + " The author part ends with a period."


def apa_surnames(names: list[Name], conj: str) -> str:
	if len(names) == 1:
		return names[0].last
	if len(names) == 2:
		return f"{names[0].last} {conj} {names[1].last}"
	return f"{names[0].last} et al."


def page_label(page: str, dash: str = EN_DASH) -> str:
	page = page.strip()
	if not page:
		return ""
	return ("pp. " if is_range(page) else "p. ") + range_text(page, dash)


def apa(source_type: str, s: Source) -> list[Output]:
	parts: list[Part] = []
	date_txt = s.date.apa() if s.date else "n.d."
	date_rule = "Year in parentheses, followed by a period."
	if s.date and s.date.month:
		date_rule = "Year, comma, then month and day, all in parentheses, followed by a period."
	if not s.date:
		date_rule = "No date is written as n.d. in parentheses, followed by a period."

	if s.authors:
		author_txt, author_rule = apa_author_text(s.authors)
		parts.append(Part(author_txt + " ", name="Authors", note=author_rule))
		parts.append(Part(f"({date_txt}). ", name="Date", note=date_rule))

	if source_type == "book":
		parts.append(Part(s.title, italic=True, name="Book title", note="Italicize the book title. A period follows, after the edition if there is one. " + SENTENCE_CASE))
		if s.edition:
			parts.append(Part(f" ({ordinal(s.edition)} ed.)", name="Edition", note="Edition number in parentheses right after the title, not italic, written like (2nd ed.)."))
		parts.append(Part(". "))
		parts.append(Part(end_with(s.publisher, ".") + " ", name="Publisher", note="Publisher name, followed by a period. Leave out words like Inc. or Ltd."))
	elif source_type == "journal":
		parts.append(Part(end_with(s.title, ".") + " ", name="Article title", note="Article title is plain text, not italic and no quotation marks, followed by a period. " + SENTENCE_CASE))
		parts.append(Part(s.container, italic=True, name="Journal name", note="Italicize the journal name and capitalize its major words."))
		parts.append(Part(", "))
		parts.append(Part(s.volume, italic=True, name="Volume", note="Volume number in italics, right after a comma."))
		if s.issue:
			parts.append(Part(f"({s.issue})", name="Issue", note="Issue number in parentheses, directly after the volume with no space, not italic."))
		parts.append(Part(", " + range_text(s.pages, EN_DASH) + ". ", name="Page range", note="Comma, then the article's page range with an en dash between the numbers, then a period. No p. or pp."))
	else:
		if s.authors:
			parts.append(Part(s.title, italic=True, name="Page title", note="Italicize the title of the web page, followed by a period. " + SENTENCE_CASE))
			parts.append(Part(". "))
		else:
			parts.append(Part(s.title, italic=True, name="Page title", note="With no author, the italic page title moves to the front, followed by a period. " + SENTENCE_CASE))
			parts.append(Part(". "))
			parts.append(Part(f"({date_txt}). ", name="Date", note=date_rule))
		parts.append(Part(end_with(s.container, ".") + " ", name="Website name", note="Website name in plain text, followed by a period. Skip it if it is the same as the author."))

	link = s.doi if source_type != "website" else s.url
	if link:
		parts.append(Part(link, name="DOI or URL", note="The DOI as a full https://doi.org/ link, or the URL. No period after it."))

	ref = Output("apa_reference", "Reference list entry", parts, tips=[
		"Put this on your References page, which starts on a new page with the heading References centered and bold.",
		"Entries are double spaced, in alphabetical order by the first author's last name, with a half-inch hanging indent. A hanging indent means the first line starts at the margin and the lines under it are pushed in.",
	])

	who = apa_surnames(s.authors, "&") if s.authors else s.title
	who_narr = apa_surnames(s.authors, "and") if s.authors else s.title
	year = s.year or "n.d."
	page = page_label(s.cite_page)
	who_italic = not s.authors
	paren_parts = [Part("(")]
	paren_parts.append(Part(who, italic=who_italic, name="Author", note="Author last name only. Two authors joined with &; three or more, the first author plus et al." if s.authors else "No author: use the title instead."))
	paren_parts.append(Part(", " + year, name="Year", note="Comma, then the year."))
	if page:
		paren_parts.append(Part(", " + page, name="Page", note="Comma, then p. for one page or pp. for a range. Required for direct quotes."))
	paren_parts.append(Part(")"))
	paren = Output("apa_parenthetical", "In-text citation, parenthetical", paren_parts, tips=[
		"The whole citation sits inside one set of parentheses.",
		"Place it at the end of the sentence, before the period.",
	])

	narr_parts = [
		Part(who_narr, italic=who_italic, name="Author in your sentence", note="Use the author name as part of your sentence. Two authors are joined with the word and, not &."),
		Part(f" ({year})", name="Year", note="Year in parentheses right after the name."),
	]
	narr_tips = ["Example: Smith (2020) found that..."]
	if page:
		narr_tips.append(f"For a direct quote, put ({page}) after the closing quotation mark.")
	return [ref, paren, Output("apa_narrative", "In-text citation, narrative", narr_parts, tips=narr_tips)]


# ---------------------------------------------------------------------------
# MLA 9
# ---------------------------------------------------------------------------


def mla_author_text(names: list[Name]) -> tuple[str, str]:
	if len(names) == 1:
		text = names[0].inverted()
		rule = "An organization as author is written out in full." if names[0].is_org else "Last name, a comma, then the full first name as it appears on the source."
	elif len(names) == 2:
		text = f"{names[0].inverted()}, and {names[1].natural()}"
		rule = "First author last name first; second author first name first, joined with a comma and the word and."
	else:
		text = f"{names[0].inverted()}, et al."
		rule = "With three or more authors, list only the first author, last name first, followed by a comma and et al."
	return end_with(text, "."), rule + " The author part ends with a period."


def mla_surnames(names: list[Name]) -> str:
	if len(names) == 1:
		return names[0].last
	if len(names) == 2:
		return f"{names[0].last} and {names[1].last}"
	return f"{names[0].last} et al."


def mla(source_type: str, s: Source) -> list[Output]:
	parts: list[Part] = []
	if s.authors:
		t, r = mla_author_text(s.authors)
		parts.append(Part(t + " ", name="Author", note=r))

	if source_type == "book":
		parts.append(Part(s.title, italic=True, name="Book title", note="Italicize the book title, followed by a period. " + TITLE_CASE))
		parts.append(Part(". "))
		if s.edition:
			parts.append(Part(f"{ordinal(s.edition)} ed., ", name="Edition", note="Edition written like 2nd ed., followed by a comma."))
		parts.append(Part(f"{s.publisher}, {s.year}.", name="Publisher and year", note="Publisher, a comma, then the year, then a period."))
	elif source_type == "journal":
		parts.append(Part(f"{LQ}{end_with(s.title, '.')}{RQ} ", name="Article title", note="Article title in quotation marks, with the period inside the closing quotation mark. " + TITLE_CASE))
		parts.append(Part(s.container, italic=True, name="Journal name", note="Italicize the journal name."))
		bits = f", vol. {s.volume}"
		note = "Comma, then vol. and the volume number"
		if s.issue:
			bits += f", no. {s.issue}"
			note += ", then a comma and no. with the issue number"
		parts.append(Part(bits, name="Volume and issue", note=note + "."))
		parts.append(Part(f", {s.year}", name="Year", note="Comma, then the year."))
		parts.append(Part(f", {page_label(s.pages, '-')}", name="Pages", note="Comma, then pp. and the page range with a hyphen, or p. for a single page."))
		if s.doi:
			parts.append(Part(f", {s.doi}", name="DOI or URL", note="Comma, then the DOI as an https://doi.org/ link."))
		parts.append(Part("."))
	else:
		parts.append(Part(f"{LQ}{end_with(s.title, '.')}{RQ} ", name="Page title", note="Page title in quotation marks, with the period inside the closing quotation mark. " + TITLE_CASE))
		parts.append(Part(s.container, italic=True, name="Website name", note="Italicize the website name."))
		if s.date:
			parts.append(Part(f", {s.date.mla()}", name="Date published", note="Comma, then the date as day, abbreviated month, year. Example: 15 Mar. 2021."))
		parts.append(Part(f", {strip_scheme(s.url)}.", name="URL", note="Comma, then the URL without https://, then a period."))
		if s.accessed:
			parts.append(Part(f" Accessed {s.accessed.mla()}.", name="Access date", note="The word Accessed, then the date you viewed it, then a period. Recommended when the page has no date."))

	works = Output("mla_works_cited", "Works Cited entry", parts, tips=[
		"Put this on your Works Cited page, which starts on a new page with the title Works Cited centered, not bold.",
		"Entries are double spaced, in alphabetical order, with a half-inch hanging indent. A hanging indent means the first line starts at the margin and the lines under it are pushed in.",
	])

	if s.authors:
		who_part = Part(mla_surnames(s.authors), name="Author", note="Author last name only. Two authors joined with and; three or more, the first author plus et al.")
	else:
		who_part = Part(f"{LQ}{short_title(s.title)}{RQ}" if source_type != "book" else short_title(s.title),
			italic=source_type == "book", name="Short title", note="No author: use a shortened title, formatted the same way as in the Works Cited entry.")
	intext = [Part("("), who_part]
	if s.cite_page:
		intext.append(Part(" " + range_text(s.cite_page, "-"), name="Page", note="A space, then the page number. No comma and no p."))
	intext.append(Part(")"))
	cite = Output("mla_in_text", "In-text citation", intext, tips=[
		"The whole citation sits inside one set of parentheses.",
		"Place it at the end of the sentence, before the period. Example: ...as one study shows (Smith 45).",
	])
	return [works, cite]


# ---------------------------------------------------------------------------
# Chicago 18 and Turabian 9, notes and bibliography
# Turabian 9 follows Chicago 17 rules: place of publication, and longer
# author lists before et al.
# ---------------------------------------------------------------------------


def chicago(source_type: str, s: Source, turabian: bool = False) -> list[Output]:
	cite_page = range_text(s.cite_page, EN_DASH) if s.cite_page else ""
	names = s.authors
	bib_max, bib_keep = (10, 7) if turabian else (6, 3)
	note_max = 3 if turabian else 2
	title_note = "Use headline-style capitalization: capitalize the first word, the last word, and all major words."

	# ---- Bibliography ----
	b: list[Part] = []
	if names:
		if len(names) == 1:
			text = names[0].inverted()
			rule = "Last name, a comma, then the first name."
		elif len(names) <= bib_max:
			text = series([names[0].inverted()] + [n.natural() for n in names[1:]])
			if len(names) == 2:
				text = f"{names[0].inverted()}, and {names[1].natural()}"
			rule = "First author last name first; the others first name first. Separate with commas and put and before the last author."
		else:
			text = names[0].inverted() + ", " + ", ".join(n.natural() for n in names[1:bib_keep]) + ", et al."
			rule = f"With more than {bib_max} authors, list the first {bib_keep}, then et al."
		b.append(Part(end_with(text, ".") + " ", name="Author", note=rule + " The author part ends with a period."))
	elif source_type == "website":
		b.append(Part(end_with(s.container, ".") + " ", name="Website owner", note="No author: start with the name of the website or the organization that runs it, followed by a period."))

	if source_type == "book":
		b.append(Part(s.title, italic=True, name="Book title", note="Italicize the book title, followed by a period. " + title_note))
		b.append(Part(". "))
		if s.edition:
			b.append(Part(f"{ordinal(s.edition)} ed. ", name="Edition", note="Edition written like 2nd ed. followed by a space."))
		year = s.year or "n.d."
		if turabian:
			if s.place:
				b.append(Part(f"{s.place}: {s.publisher}, {year}.", name="Place, publisher, and year", note="City, a colon, the publisher, a comma, then the year and a period."))
			else:
				b.append(Part(f"{s.publisher}, {year}.", name="Publisher and year", note="Turabian normally puts the city of publication first, followed by a colon. Add it if you know it. Then publisher, comma, year, period."))
		else:
			b.append(Part(f"{s.publisher}, {year}.", name="Publisher and year", note="Publisher, a comma, then the year, then a period. The 18th edition no longer requires the city."))
		if s.doi:
			b.append(Part(f" {s.doi}.", name="DOI or URL", note="For a book read online, add the DOI or URL at the end, followed by a period."))
	elif source_type == "journal":
		b.append(Part(f"{LQ}{end_with(s.title, '.')}{RQ} ", name="Article title", note="Article title in quotation marks with the period inside. " + title_note))
		b.append(Part(s.container, italic=True, name="Journal name", note="Italicize the journal name."))
		vol = f" {s.volume}"
		vol_note = "A space, then the volume number, no comma and no vol."
		if s.issue:
			vol += f", no. {s.issue}"
			vol_note += " Then a comma, no., and the issue number."
		b.append(Part(vol, name="Volume and issue", note=vol_note))
		b.append(Part(f" ({s.year or 'n.d.'})", name="Year", note="Year in parentheses."))
		b.append(Part(f": {range_text(s.pages, EN_DASH)}.", name="Page range", note="A colon, then the article's page range with an en dash, then a period."))
		if s.doi:
			b.append(Part(f" {s.doi}.", name="DOI or URL", note="The DOI as an https://doi.org/ link, followed by a period."))
	else:
		b.append(Part(f"{LQ}{end_with(s.title, '.')}{RQ} ", name="Page title", note="Page title in quotation marks with the period inside. " + title_note))
		if names:
			b.append(Part(end_with(s.container, ",") + " ", name="Website name", note="Website name in plain text, not italic, followed by a comma."))
		if s.date:
			b.append(Part(f"{s.date.long_us()}. ", name="Date published", note="Date as month, day, comma, year, followed by a period."))
		elif s.accessed:
			b.append(Part(f"Accessed {s.accessed.long_us()}. ", name="Access date", note="If there is no published date, write Accessed and the date you viewed it, then a period."))
		b.append(Part(f"{s.url}.", name="URL", note="The full URL, followed by a period."))
	if b and not b[-1].text.rstrip().endswith("."):
		b[-1].text = end_with(b[-1].text, ".")

	style_name = "Turabian" if turabian else "Chicago"
	bib = Output("chicago_bibliography", "Bibliography entry", b, tips=[
		"Put this in your Bibliography, which starts on a new page with the title Bibliography centered.",
		"Entries are in alphabetical order with a half-inch hanging indent. A hanging indent means the first line starts at the margin and the lines under it are pushed in. "
		+ ("Turabian student papers single space each entry with a blank line between entries." if turabian else "Check whether your instructor wants single or double spacing."),
	])

	# ---- Full note ----
	def note_authors() -> str:
		nat = [x.natural() for x in names]
		if len(nat) > note_max:
			return f"{nat[0]} et al."
		return series(nat)

	n: list[Part] = []
	who_rule = (f"Author names in normal order, first name first, followed by a comma. "
		f"Up to {note_max} authors are all listed; with more, write the first author and et al.")
	if names:
		n.append(Part(note_authors() + ", ", name="Author", note=who_rule))
	if source_type == "book":
		n.append(Part(s.title, italic=True, name="Book title", note="Italicize the book title."))
		where = f"{s.place}: " if (turabian and s.place) else ""
		pub_bits = f"{where}{s.publisher}, {s.year or 'n.d.'}"
		ed = f", {ordinal(s.edition)} ed." if s.edition else ""
		n.append(Part(f"{ed} ({pub_bits})", name="Publication facts",
			note=("Comma and the edition, then " if ed else "") + ("city, colon, " if where else "") + "publisher, comma, year, all inside parentheses. No comma before the opening parenthesis."))
		if cite_page:
			n.append(Part(f", {cite_page}", name="Page", note="Comma, then just the page number. No p."))
		n.append(Part("."))
	elif source_type == "journal":
		n.append(Part(f"{LQ}{end_with(s.title, ',')}{RQ} ", name="Article title", note="Article title in quotation marks with the comma inside the closing quotation mark."))
		n.append(Part(s.container, italic=True, name="Journal name", note="Italicize the journal name."))
		issue = f", no. {s.issue}" if s.issue else ""
		n.append(Part(f" {s.volume}{issue} ({s.year or 'n.d.'})", name="Volume, issue, and year", note="Volume, then comma and no. with the issue, then the year in parentheses."))
		if cite_page:
			n.append(Part(f": {cite_page}", name="Page", note="A colon, then the page you are citing."))
		if s.doi:
			n.append(Part(f", {s.doi}", name="DOI or URL", note="Comma, then the DOI link."))
		n.append(Part("."))
	else:
		n.append(Part(f"{LQ}{end_with(s.title, ',')}{RQ} ", name="Page title", note="Page title in quotation marks with the comma inside."))
		n.append(Part(s.container, name="Website name", note="Website name in plain text."))
		if s.date:
			n.append(Part(f", {s.date.long_us()}", name="Date published", note="Comma, then month, day, comma, year."))
		elif s.accessed:
			n.append(Part(f", accessed {s.accessed.long_us()}", name="Access date", note="If there is no published date: comma, the word accessed, then the date."))
		n.append(Part(f", {s.url}.", name="URL", note="Comma, the full URL, then a period."))
	note_full = Output("chicago_note", "Footnote, first time you cite this source", n, tips=[
		"In Word, insert the footnote first with Alt+Control+F, then paste this text. Word adds the note number for you.",
	])

	# ---- Short note ----
	def short_authors() -> str:
		lasts = [x.last for x in names]
		if len(lasts) > note_max:
			return f"{lasts[0]} et al."
		return series(lasts)

	sh: list[Part] = []
	if names:
		sh.append(Part(short_authors() + ", ", name="Author last name", note="Last name only, followed by a comma."))
	st = short_title(s.title)
	if source_type == "book":
		sh.append(Part(st, italic=True, name="Short title", note="Shortened title, up to four words, in italics. You can adjust which words to keep."))
		sh.append(Part(f", {cite_page}." if cite_page else ".", name="Page" if cite_page else "", note="Comma, then the page number, then a period." if cite_page else ""))
	elif cite_page:
		sh.append(Part(f"{LQ}{st},{RQ} ", name="Short title", note="Shortened title, up to four words, in quotation marks with a comma inside the closing mark. You can adjust which words to keep."))
		sh.append(Part(f"{cite_page}.", name="Page", note="The page number, then a period."))
	else:
		sh.append(Part(f"{LQ}{st}.{RQ}", name="Short title", note="Shortened title, up to four words, in quotation marks with the period inside the closing mark. You can adjust which words to keep."))
	note_short = Output("chicago_short_note", "Footnote, later times you cite this source", sh, tips=[
		f"{style_name} prefers this shorter form over Ibid. every time after the first note for the same source. Always include the page number.",
	])
	return [bib, note_full, note_short]


def turabian(source_type: str, s: Source) -> list[Output]:
	return chicago(source_type, s, turabian=True)


# ---------------------------------------------------------------------------
# ASA 7 (sociology)
# ---------------------------------------------------------------------------


def asa(source_type: str, s: Source) -> list[Output]:
	p: list[Part] = []
	names = s.authors
	year = s.year or "n.d."
	if names:
		if len(names) == 1:
			t = names[0].inverted()
		elif len(names) == 2:
			t = f"{names[0].inverted()}, and {names[1].natural()}"
		else:
			t = series([names[0].inverted()] + [n.natural() for n in names[1:]])
		p.append(Part(end_with(t, ".") + " ", name="Authors", note="First author last name first, then a comma and the full first name. Other authors first name first. List every author, with and before the last. Ends with a period."))
	elif source_type == "website":
		p.append(Part(end_with(s.container, ".") + " ", name="Website owner", note="No author: start with the organization or website name, followed by a period."))
	p.append(Part(f"{year}. ", name="Year", note="The year right after the authors, followed by a period. No parentheses. No date is written n.d."))

	if source_type == "book":
		p.append(Part(s.title, italic=True, name="Book title", note="Italicize the book title, followed by a period. " + TITLE_CASE))
		p.append(Part(". "))
		if s.edition:
			p.append(Part(f"{ordinal(s.edition)} ed. ", name="Edition", note="Edition written like 2nd ed., followed by a space."))
		if s.place:
			p.append(Part(f"{s.place}: {s.publisher}.", name="Place and publisher", note="City, a colon, then the publisher and a period."))
		else:
			p.append(Part(f"{s.publisher}.", name="Publisher", note="Publisher, then a period. If you know the city, you can put it first, followed by a colon."))
		if s.doi:
			p.append(Part(f" {s.doi}.", name="DOI or URL", note="The DOI or URL at the end, followed by a period."))
	elif source_type == "journal":
		p.append(Part(f"{LQ}{end_with(s.title, '.')}{RQ} ", name="Article title", note="Article title in quotation marks with the period inside. " + TITLE_CASE))
		p.append(Part(s.container, italic=True, name="Journal name", note="Italicize the journal name."))
		issue = f"({s.issue})" if s.issue else ""
		p.append(Part(f" {s.volume}{issue}:{range_text(s.pages, '-')}.", name="Volume, issue, and pages",
			note="A space, the volume, the issue in parentheses with no space, a colon with no space, the page range, then a period. Example: 97(3):56-79."))
		d = bare_doi(s.doi)
		if d:
			p.append(Part(f" doi:{d}.", name="DOI", note="The letters doi, a colon, the DOI number with no space, then a period."))
		elif s.doi:
			p.append(Part(f" {s.doi}.", name="URL", note="The URL, followed by a period."))
	else:
		p.append(Part(f"{LQ}{end_with(s.title, '.')}{RQ} ", name="Page title", note="Page title in quotation marks with the period inside. " + TITLE_CASE))
		if names:
			p.append(Part(end_with(s.container, ".") + " ", name="Website name", note="Website name, followed by a period."))
		if s.accessed:
			p.append(Part(f"Accessed {s.accessed.long_us()}. ", name="Access date", note="The word Accessed, the date you viewed it as month, day, comma, year, then a period."))
		p.append(Part(f"{s.url}.", name="URL", note="The full URL, followed by a period."))
	ref = Output("asa_reference", "References entry", p, tips=[
		"Put this on your References page, titled REFERENCES in capital letters.",
		"Entries are double spaced, in alphabetical order, with a half-inch hanging indent. A hanging indent means the first line starts at the margin and the lines under it are pushed in.",
	])

	lasts = [n.last for n in names]
	if not lasts:
		who = s.container if source_type == "website" else short_title(s.title)
		rule = "No author: use the organization or website name."
	elif len(lasts) <= 3:
		who = series(lasts)
		rule = "Author last names. With three authors, name all three the first time, then use the first author and et al. after that."
	else:
		who = f"{lasts[0]} et al."
		rule = "Four or more authors: the first author's last name and et al."
	it = [Part("("), Part(who, name="Author", note=rule), Part(f" {year}", name="Year", note="A space and the year. No comma between author and year.")]
	if s.cite_page:
		it.append(Part(f":{range_text(s.cite_page, '-')}", name="Page", note="A colon right after the year with no space, then the page. Example: 2012:45."))
	it.append(Part(")"))
	tips = ["The whole citation sits inside one set of parentheses, at the end of the sentence before the period."]
	if len(lasts) == 3:
		tips.append(f"After the first time, write ({lasts[0]} et al. {year}).")
	return [ref, Output("asa_in_text", "In-text citation", it, tips=tips)]


# ---------------------------------------------------------------------------
# Harvard (Cite Them Right)
# ---------------------------------------------------------------------------


def harvard(source_type: str, s: Source) -> list[Output]:
	p: list[Part] = []
	names = s.authors
	year = s.year or "no date"
	if names:
		h = [n.harvard() for n in names]
		t = f"{h[0]} et al." if len(h) >= 4 else series(h, oxford=False)
		p.append(Part(t + " ", name="Authors", note="Last name, a comma, then initials with periods and no spaces, like Smith, J.A. Two or three authors are joined with and, with no comma before and. Four or more: the first author and et al."))
	elif source_type == "website":
		p.append(Part(s.container + " ", name="Website owner", note="No author: start with the organization or website name."))
	p.append(Part(f"({year}) ", name="Year", note="Year in round brackets, with no punctuation after it. No date is written (no date)."))

	if source_type == "book":
		p.append(Part(s.title, italic=True, name="Book title", note="Italicize the book title, followed by a period. " + SENTENCE_CASE))
		p.append(Part(". "))
		if s.edition:
			p.append(Part(f"{ordinal(s.edition)} edn. ", name="Edition", note="Edition written like 2nd edn., followed by a space."))
		p.append(Part(end_with(s.publisher, "."), name="Publisher", note="Publisher, followed by a period. Cite Them Right no longer asks for the city."))
		if s.doi:
			p.append(Part(f" Available at: {s.doi}", name="DOI or URL", note="For an online book, write Available at, a colon, then the DOI or URL."))
	elif source_type == "journal":
		p.append(Part(f"{LSQ}{s.title}{RSQ}, ", name="Article title", note="Article title in single quotation marks, followed by a comma outside the closing mark. " + SENTENCE_CASE))
		p.append(Part(s.container, italic=True, name="Journal name", note="Italicize the journal name, followed by a comma."))
		issue = f"({s.issue})" if s.issue else ""
		p.append(Part(f", {s.volume}{issue}, ", name="Volume and issue", note="Volume, then the issue in round brackets with no space, then a comma."))
		p.append(Part(f"{page_label(s.pages)}.", name="Pages", note="pp. and the page range with an en dash, or p. for one page, then a period."))
		if s.doi:
			p.append(Part(f" Available at: {s.doi}", name="DOI or URL", note="Available at, a colon, then the DOI as an https://doi.org/ link. No period after it."))
	else:
		p.append(Part(s.title, italic=True, name="Page title", note="Italicize the page title, followed by a period. " + SENTENCE_CASE))
		p.append(Part(". "))
		p.append(Part(f"Available at: {s.url}", name="URL", note="Available at, a colon, then the full URL."))
		if s.accessed:
			p.append(Part(f" (Accessed: {s.accessed.long_uk()})", name="Access date", note="In round brackets, the word Accessed, a colon, then the date as day, month, year. Example: (Accessed: 16 December 2026)."))
		p.append(Part("."))
	ref = Output("harvard_reference", "Reference list entry", p, tips=[
		"Put this in your Reference list, in alphabetical order by author.",
		"Check your university's own Harvard guide. Many universities have small local changes.",
	])

	lasts = [n.last for n in names]
	if not lasts:
		who = s.container if source_type == "website" else s.title
	elif len(lasts) >= 4:
		who = f"{lasts[0]} et al."
	else:
		who = series(lasts, oxford=False)
	it = [Part("("), Part(who, name="Author", note="Author last names. Four or more: first author and et al."),
		Part(f", {year}", name="Year", note="Comma, then the year.")]
	if s.cite_page:
		it.append(Part(f", {page_label(s.cite_page)}", name="Page", note="Comma, then p. or pp. and the page."))
	it.append(Part(")"))
	return [ref, Output("harvard_in_text", "In-text citation", it, tips=["The whole citation sits inside round brackets, at the end of the sentence before the full stop, which is the period."])]


# ---------------------------------------------------------------------------
# AMA 11 (medicine, nursing)
# ---------------------------------------------------------------------------


def ama(source_type: str, s: Source) -> list[Output]:
	p: list[Part] = [Part("1. ", name="Reference number", note="The source's number, a period, and a space.")]
	names = s.authors
	if names:
		v = [n.vancouver() for n in names]
		t = ", ".join(v[:3]) + ", et al" if len(v) > 6 else ", ".join(v)
		p.append(Part(end_with(t, ".") + " ", name="Authors", note="Last name, a space, then initials with no periods or spaces, like Smith JA. Separate authors with commas. With more than six, list the first three and et al. Ends with a period."))

	if source_type == "book":
		p.append(Part(s.title, italic=True, name="Book title", note="Italicize the book title, followed by a period. " + TITLE_CASE))
		p.append(Part(". "))
		if s.edition:
			p.append(Part(f"{ordinal(s.edition)} ed. ", name="Edition", note="Edition written like 2nd ed., followed by a space."))
		p.append(Part(f"{s.publisher}; {s.year}.", name="Publisher and year", note="Publisher, a semicolon, the year, then a period."))
		if s.doi:
			d = bare_doi(s.doi)
			p.append(Part(f" doi:{d}" if d else f" {s.doi}", name="DOI or URL", note="doi, a colon, and the DOI with no space. No period after it."))
	elif source_type == "journal":
		p.append(Part(end_with(s.title, ".") + " ", name="Article title", note="Article title in plain text, followed by a period. " + SENTENCE_CASE))
		p.append(Part(s.container.rstrip("."), italic=True, name="Journal name", note="Italicize the journal name, followed by a period. " + ABBREV_NOTE))
		p.append(Part("."))
		issue = f"({s.issue})" if s.issue else ""
		p.append(Part(f" {s.year};{s.volume}{issue}:{range_text(s.pages, '-')}.", name="Year, volume, issue, pages",
			note="Year, semicolon, volume, issue in parentheses, colon, page range with a hyphen, then a period. No spaces inside. Example: 2019;113(4):301-315."))
		d = bare_doi(s.doi)
		if d:
			p.append(Part(f" doi:{d}", name="DOI", note="doi, a colon, and the DOI with no space. No period after it."))
		elif s.doi:
			p.append(Part(f" {s.doi}", name="URL", note="The URL. No period after it."))
	else:
		p.append(Part(end_with(s.title, ".") + " ", name="Page title", note="Page title in plain text, followed by a period."))
		p.append(Part(end_with(s.container, ".") + " ", name="Website name", note="Website name in plain text, followed by a period."))
		if s.date:
			p.append(Part(f"Published {s.date.long_us()}. ", name="Date published", note="The word Published, the date as month, day, comma, year, then a period."))
		if s.accessed:
			p.append(Part(f"Accessed {s.accessed.long_us()}. ", name="Access date", note="The word Accessed, the date, then a period. AMA requires this for web pages."))
		p.append(Part(s.url, name="URL", note="The full URL. No period after it."))
	ref = Output("ama_reference", "Reference list entry", p, tips=[NUMBER_TIP, "Put references in a list titled References, in number order, not alphabetical."])
	cite = Output("ama_in_text", "In-text citation", [Part("1", sup=True, name="Reference number", note="The source's number as superscript, placed after periods and commas, but before colons and semicolons.")],
		tips=["Example: Screen reader use is rising.1 with the 1 raised as superscript.", "AMA does not use author names or parentheses in the citation."])
	return [ref, cite]


# ---------------------------------------------------------------------------
# IEEE (engineering, computing)
# ---------------------------------------------------------------------------


def ieee(source_type: str, s: Source) -> list[Output]:
	p: list[Part] = [Part("[1] ", name="Reference number", note="The source's number in square brackets, then a space.")]
	names = s.authors
	if names:
		f = [n.ieee() for n in names]
		t = f"{f[0]} et al." if len(f) > 6 else series(f)
		p.append(Part(t + ", ", name="Authors", note="Initials first with periods and spaces, then last name, like J. A. Smith. Join two authors with and; three or more with commas and and before the last. More than six: the first author and et al. Then a comma."))

	if source_type == "book":
		p.append(Part(s.title, italic=True, name="Book title", note="Italicize the book title, followed by a comma. " + TITLE_CASE))
		ed = f", {ordinal(s.edition)} ed" if s.edition else ""
		p.append(Part(f"{ed}. ", name="Edition" if ed else "", note="Comma, then the edition written like 2nd ed, then a period." if ed else ""))
		where = f"{s.place}: " if s.place else ""
		p.append(Part(f"{where}{s.publisher}, {s.year}.", name="Place, publisher, and year",
			note="City, a colon, the publisher, a comma, the year, then a period." + ("" if s.place else " IEEE expects the city. Add it in the Place of publication field.")))
		if s.doi:
			d = bare_doi(s.doi)
			p.append(Part(f" doi: {d}." if d else f" [Online]. Available: {s.doi}", name="DOI or URL", note="doi, a colon, a space, then the DOI number."))
	elif source_type == "journal":
		p.append(Part(f"{LQ}{end_with(s.title, ',')}{RQ} ", name="Article title", note="Article title in quotation marks with a comma inside the closing mark. " + SENTENCE_CASE))
		p.append(Part(s.container, italic=True, name="Journal name", note="Italicize the journal name, followed by a comma. " + ABBREV_NOTE))
		bits = f", vol. {s.volume}" + (f", no. {s.issue}" if s.issue else "")
		p.append(Part(bits, name="Volume and issue", note="Comma, vol. and the volume, comma, no. and the issue."))
		p.append(Part(f", {page_label(s.pages)}", name="Pages", note="Comma, pp. and the page range with an en dash."))
		p.append(Part(f", {s.date.ieee() if s.date else ''}", name="Date", note="Comma, then the abbreviated month if known, and the year."))
		d = bare_doi(s.doi)
		if d:
			p.append(Part(f", doi: {d}.", name="DOI", note="Comma, doi, a colon, a space, the DOI number, then a period."))
		else:
			p.append(Part("."))
			if s.doi:
				p.append(Part(f" [Online]. Available: {s.doi}", name="URL", note="[Online]. then Available, a colon, and the URL."))
	else:
		p.append(Part(f"{LQ}{end_with(s.title, '.')}{RQ} ", name="Page title", note="Page title in quotation marks with a period inside."))
		p.append(Part(end_with(s.container, ".") + " ", name="Website name", note="Website name, followed by a period."))
		if s.accessed:
			p.append(Part(f"Accessed: {s.accessed.ieee()}. ", name="Access date", note="Accessed, a colon, then the date like Dec. 16, 2026, then a period."))
		p.append(Part(f"[Online]. Available: {s.url}", name="URL", note="[Online]. then Available, a colon, and the URL. No period after it."))
	ref = Output("ieee_reference", "Reference list entry", p, tips=[NUMBER_TIP, "Put references in a list titled References, in number order."])
	cite = Output("ieee_in_text", "In-text citation", [Part("[1]", name="Reference number", note="The source's number in square brackets, inside the sentence before the period.")],
		tips=["Example: as shown in [1].", "To cite a page: [1, p. 45]."])
	return [ref, cite]


# ---------------------------------------------------------------------------
# ACS (chemistry)
# ---------------------------------------------------------------------------


def acs(source_type: str, s: Source) -> list[Output]:
	p: list[Part] = [Part("(1) ", name="Reference number", note="The source's number in parentheses, then a space.")]
	names = s.authors
	if names:
		t = "; ".join(n.apa() for n in names)
		p.append(Part(end_with(t, ".") + " ", name="Authors", note="Last name, comma, initials with periods. Separate every author with a semicolon. List all authors. Ends with a period."))

	if source_type == "book":
		p.append(Part(s.title, italic=True, name="Book title", note="Italicize the book title. " + TITLE_CASE))
		ed = f", {ordinal(s.edition)} ed." if s.edition else ""
		p.append(Part(f"{ed}; ", name="Edition" if ed else "", note="Comma, then the edition written like 2nd ed., then a semicolon." if ed else ""))
		where = f": {s.place}" if s.place else ""
		p.append(Part(f"{s.publisher}{where}, {s.year}.", name="Publisher, place, and year",
			note="Publisher, a colon, the city, a comma, the year, then a period." + ("" if s.place else " ACS expects the city. Add it in the Place of publication field.")))
		d = bare_doi(s.doi)
		if d:
			p.append(Part(f" DOI: {d}.", name="DOI", note="DOI in capitals, a colon, a space, the DOI number, then a period."))
	elif source_type == "journal":
		p.append(Part(end_with(s.title, ".") + " ", name="Article title", note="Article title in plain text, followed by a period. " + TITLE_CASE))
		p.append(Part(s.container, italic=True, name="Journal name", note="Italicize the abbreviated journal name. " + ABBREV_NOTE))
		p.append(Part(" "))
		p.append(Part(s.year, bold=True, name="Year", note="The year in bold, followed by a comma."))
		p.append(Part(", "))
		p.append(Part(s.volume, italic=True, name="Volume", note="The volume number in italics."))
		if s.issue:
			p.append(Part(f" ({s.issue})", name="Issue", note="A space, then the issue in parentheses."))
		p.append(Part(f", {range_text(s.pages, EN_DASH)}.", name="Pages", note="Comma, the page range with an en dash, then a period."))
		d = bare_doi(s.doi)
		if d:
			p.append(Part(f" DOI: {d}.", name="DOI", note="DOI in capitals, a colon, a space, the DOI number, then a period."))
		elif s.doi:
			p.append(Part(f" {s.doi}", name="URL", note="The URL."))
	else:
		p.append(Part(end_with(s.title, ".") + " ", name="Page title", note="Page title in plain text, followed by a period."))
		p.append(Part(end_with(s.container, ".") + " ", name="Website name", note="Website name, followed by a period."))
		p.append(Part(s.url, name="URL", note="The full URL."))
		if s.accessed:
			p.append(Part(f" (accessed {s.accessed.iso()})", name="Access date", note="In parentheses, the word accessed and the date as year-month-day."))
		p.append(Part("."))
	ref = Output("acs_reference", "Reference list entry", p, tips=[NUMBER_TIP, "Put references in a list titled References, in number order."])
	cite = Output("acs_in_text", "In-text citation", [Part("1", sup=True, name="Reference number", note="The source's number as superscript, after any punctuation.")],
		tips=["ACS also allows italic numbers in parentheses, like (1), or author and year. Use whichever your instructor asks for."])
	return [ref, cite]


# ---------------------------------------------------------------------------
# CSE 9, citation-sequence (biology)
# ---------------------------------------------------------------------------


def cse(source_type: str, s: Source) -> list[Output]:
	p: list[Part] = [Part("1. ", name="Reference number", note="The source's number, a period, and a space.")]
	names = s.authors
	if names:
		v = [n.vancouver() for n in names]
		t = ", ".join(v[:10]) + ", et al" if len(v) > 10 else ", ".join(v)
		p.append(Part(end_with(t, ".") + " ", name="Authors", note="Last name, a space, then initials with no periods, like Smith JA. Separate authors with commas. With more than ten, list ten and et al. Ends with a period."))

	if source_type == "book":
		p.append(Part(end_with(s.title, ".") + " ", name="Book title", note="Book title in plain text, not italic, followed by a period. " + SENTENCE_CASE))
		if s.edition:
			p.append(Part(f"{ordinal(s.edition)} ed. ", name="Edition", note="Edition written like 2nd ed., followed by a space."))
		where = f"{s.place}: " if s.place else ""
		p.append(Part(f"{where}{s.publisher}; {s.year}.", name="Place, publisher, and year",
			note="City, a colon, the publisher, a semicolon, the year, then a period." + ("" if s.place else " CSE expects the city. Add it in the Place of publication field.")))
		if s.doi:
			p.append(Part(f" {s.doi}", name="DOI or URL", note="The DOI as an https://doi.org/ link, or the URL."))
	elif source_type == "journal":
		p.append(Part(end_with(s.title, ".") + " ", name="Article title", note="Article title in plain text, followed by a period. " + SENTENCE_CASE))
		p.append(Part(end_with(s.container, ".") + " ", name="Journal name", note="Journal name in plain text, not italic, followed by a period. " + ABBREV_NOTE))
		issue = f"({s.issue})" if s.issue else ""
		p.append(Part(f"{s.year};{s.volume}{issue}:{range_text(s.pages, EN_DASH)}.", name="Year, volume, issue, pages",
			note="Year, semicolon, volume, issue in parentheses, colon, page range, then a period. No spaces inside."))
		if s.doi:
			p.append(Part(f" {s.doi}", name="DOI", note="The DOI as an https://doi.org/ link."))
	else:
		p.append(Part(end_with(s.title, ".") + " ", name="Page title", note="Page title in plain text, followed by a period."))
		date = f" {s.date.cse()}" if s.date else ""
		acc = f" [accessed {s.accessed.cse()}]" if s.accessed else ""
		p.append(Part(f"{s.container};{date}{acc}. ", name="Website name and dates",
			note="Website name, a semicolon, the date published as year, abbreviated month, day, then the access date in square brackets, then a period. Example: 2021 Mar 15 [accessed 2026 Dec 16]."))
		p.append(Part(s.url, name="URL", note="The full URL."))
	ref = Output("cse_reference", "Reference list entry", p, tips=[NUMBER_TIP, "Put references in a list titled References, in number order."])
	cite = Output("cse_in_text", "In-text citation", [Part("1", sup=True, name="Reference number", note="The source's number as superscript, or in square brackets if your instructor prefers.")],
		tips=["Reuse the same number every time you cite this source again."])
	return [ref, cite]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

_BUILDERS = {
	"apa7": apa, "mla9": mla, "chicago18": chicago, "turabian9": turabian,
	"asa7": asa, "harvard": harvard, "ama11": ama, "ieee": ieee, "acs": acs, "cse9": cse,
}


def build(style: str, source_type: str, values: dict[str, str]) -> Result:
	if style not in _BUILDERS:
		raise CitationError("", f"Unknown style: {style}")
	src = read_source(source_type, values)
	return Result(style, source_type, _BUILDERS[style](source_type, src))
