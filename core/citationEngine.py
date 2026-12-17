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
	("chicago18ad", "Chicago, 18th edition, author-date"),
	("turabian9", "Turabian, 9th edition, notes and bibliography"),
	("turabian9ad", "Turabian, 9th edition, author-date"),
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
	("social", "Social sciences: psychology, education, sociology", ["apa7", "asa7", "chicago18ad", "turabian9ad", "harvard"]),
	("business", "Business and general use", ["apa7", "harvard"]),
	("health", "Health: medicine, nursing, public health", ["ama11", "apa7"]),
	("science", "Natural sciences: chemistry, biology", ["acs", "cse9", "chicago18ad"]),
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
	("chapter", "Chapter in an edited book"),
	("news", "Newspaper or magazine article"),
	("video", "Video"),
	("podcast", "Podcast episode"),
	("report", "Report"),
	("thesis", "Dissertation or thesis"),
	("ai", "AI tool output, such as ChatGPT"),
]
BASE_TYPES = {"book", "journal", "website"}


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
	"chapter": [
		FieldSpec("authors", "Chapter authors", AUTHORS_HINT, required=True, multiline=True),
		FieldSpec("date", "Year published", DATE_HINT, required=True),
		FieldSpec("title", "Chapter title", "Include any subtitle after a colon.", required=True),
		FieldSpec("editors", "Book editors", "One editor per line, last name first. Example: Lee, Kwan", required=True, multiline=True),
		FieldSpec("container", "Book title", "Title of the whole book.", required=True),
		FieldSpec("edition", "Edition", "Optional. Leave blank for a first edition. Example: 2"),
		FieldSpec("pages", "Chapter page range", "Optional, but most styles want it. Example: 45-67"),
		FieldSpec("publisher", "Publisher", "Example: Routledge", required=True),
		FieldSpec("place", "Place of publication", "Optional. City. Turabian, ASA, IEEE, ACS, and CSE use it."),
		FieldSpec("doi", "DOI or URL", DOI_HINT),
		FieldSpec("cite_page", "Page cited", PAGE_HINT),
	],
	"news": [
		FieldSpec("authors", "Authors", "Optional. " + AUTHORS_HINT, multiline=True),
		FieldSpec("date", "Date published", "Year-month-day. Example: 2021-03-15", required=True),
		FieldSpec("title", "Article title", "Headline of the article.", required=True),
		FieldSpec("container", "Newspaper or magazine name", "Example: The New York Times", required=True),
		FieldSpec("pages", "Page", "Optional, for print. Example: A1"),
		FieldSpec("url", "URL", "Optional, for online articles. Full web address."),
		FieldSpec("accessed", "Date you accessed it", "Optional. " + DATE_HINT),
		FieldSpec("cite_page", "Page cited", PAGE_HINT),
	],
	"video": [
		FieldSpec("authors", "Creator or channel", "A person, last name first, or a channel or organization name with no comma.", required=True, multiline=True),
		FieldSpec("date", "Date posted", "Year-month-day. Example: 2021-03-15", required=True),
		FieldSpec("title", "Video title", "", required=True),
		FieldSpec("container", "Platform or website", "Example: YouTube", required=True),
		FieldSpec("url", "URL", "Full web address of the video.", required=True),
		FieldSpec("accessed", "Date you watched it", "Optional. " + DATE_HINT),
	],
	"podcast": [
		FieldSpec("authors", "Hosts", "One host per line, last name first.", required=True, multiline=True),
		FieldSpec("date", "Date released", "Year-month-day. Example: 2021-03-15", required=True),
		FieldSpec("title", "Episode title", "", required=True),
		FieldSpec("episode", "Episode number", "Optional. Example: 42"),
		FieldSpec("container", "Podcast name", "", required=True),
		FieldSpec("publisher", "Production company", "Optional. Example: NPR"),
		FieldSpec("url", "URL", "Optional. Web address of the episode."),
		FieldSpec("accessed", "Date you listened", "Optional. " + DATE_HINT),
	],
	"report": [
		FieldSpec("authors", "Authors or organization", AUTHORS_HINT, required=True, multiline=True),
		FieldSpec("date", "Year published", DATE_HINT, required=True),
		FieldSpec("title", "Report title", "", required=True),
		FieldSpec("report_number", "Report number", "Optional. Example: NCES 2021-144"),
		FieldSpec("publisher", "Publisher", "Optional. Leave blank if it is the same as the author organization."),
		FieldSpec("place", "Place of publication", "Optional. City."),
		FieldSpec("url", "URL", "Optional. Full web address."),
		FieldSpec("accessed", "Date you accessed it", "Optional. " + DATE_HINT),
		FieldSpec("cite_page", "Page cited", PAGE_HINT),
	],
	"thesis": [
		FieldSpec("authors", "Author", AUTHORS_HINT, required=True, multiline=True),
		FieldSpec("date", "Year completed", DATE_HINT, required=True),
		FieldSpec("title", "Title", "", required=True),
		FieldSpec("thesis_type", "Type", "Doctoral dissertation, or Master's thesis", required=True),
		FieldSpec("publisher", "University", "Example: University of Kentucky", required=True),
		FieldSpec("place", "Place", "Optional. City of the university. IEEE, ACS, and CSE use it."),
		FieldSpec("container", "Database or archive", "Optional. Example: ProQuest Dissertations and Theses Global"),
		FieldSpec("url", "URL", "Optional. Full web address."),
		FieldSpec("cite_page", "Page cited", PAGE_HINT),
	],
	"ai": [
		FieldSpec("title", "AI tool name", "Example: ChatGPT", required=True),
		FieldSpec("publisher", "Company", "Example: OpenAI", required=True),
		FieldSpec("version", "Version", "Optional. Example: GPT-5"),
		FieldSpec("date", "Date you used it", "Year-month-day. Example: 2026-12-16", required=True),
		FieldSpec("prompt", "Prompt you typed", "Recommended. MLA and Chicago quote it. Example: Explain how a hanging indent works"),
		FieldSpec("url", "URL", "Web address of the tool. Example: https://chatgpt.com", required=True),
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
	editors: list[Name] = field(default_factory=list)
	episode: str = ""
	report_number: str = ""
	thesis_type: str = ""
	version: str = ""
	prompt: str = ""

	@property
	def doctoral(self) -> bool:
		t = self.thesis_type.lower()
		return not ("master" in t or t.startswith("m"))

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
		editors=parse_authors(v.get("editors", "")),
		episode=v.get("episode", ""),
		report_number=v.get("report_number", ""),
		thesis_type=v.get("thesis_type", ""),
		version=v.get("version", ""),
		prompt=v.get("prompt", "").strip().strip('"\u201c\u201d'),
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
	# Books and journal articles use the year only; web pages use the full date.
	date_txt = (s.date.apa() if source_type == "website" else str(s.date.year)) if s.date else "n.d."
	date_rule = "Year in parentheses, followed by a period."
	if s.date and s.date.month and source_type == "website":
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
# Shared helpers for the newer source types and the author-date styles
# ---------------------------------------------------------------------------


def P(text: str, name: str = "", note: str = "", italic: bool = False, bold: bool = False, sup: bool = False) -> Part:
	return Part(text, italic=italic, name=name, note=note, bold=bold, sup=sup)


def quoted(title: str, mark: str) -> str:
	"""Title in curly quotes with the punctuation mark inside the closing quote."""
	return f"{LQ}{end_with(title, mark)}{RQ}"


def short_q(title: str) -> str:
	return f"{LQ}{short_title(title)}{RQ}"


def thesis_label(s: Source, style: str) -> str:
	doc = s.doctoral
	return {
		"apa": "Doctoral dissertation" if doc else "Master's thesis",
		"mla": "PhD dissertation" if doc else "MA thesis",
		"chicago": "PhD diss." if doc else "Master's thesis",
		"asa": "PhD dissertation" if doc else "Master's thesis",
		"harvard": "PhD thesis" if doc else "Master's thesis",
		"ama": "Dissertation" if doc else "Master's thesis",
		"ieee": "Ph.D. dissertation" if doc else "M.S. thesis",
		"acs": "Ph.D. Dissertation" if doc else "M.S. Thesis",
		"cse": "dissertation" if doc else "master's thesis",
	}[style]


THESIS_NOTE = "Say what kind of work it is: a doctoral dissertation or a master's thesis, worded the way this style words it."
NO_AUTHOR_NOTE = "With no author, the title moves to the front."


def editors_count(eds: list[Name], one: str, many: str) -> str:
	return one if len(eds) == 1 else many


def date_line(d: DateValue | None, fmt: str, nd: str = "n.d.") -> str:
	if not d:
		return nd
	return getattr(d, fmt)()


# ---------------------------------------------------------------------------
# APA 7: newer source types
# ---------------------------------------------------------------------------


def apa_intext(who: str, italic: bool, year: str, page: str) -> list[Output]:
	if who.startswith(LQ) and who.endswith(RQ):
		# A quoted title takes the comma inside the closing quotation mark.
		paren = [P("("), P(who[:-1] + "," + RQ, "Title", "No author: a short title in quotation marks, in title case, with the comma inside the closing mark."),
			P(" " + year, "Year", "A space, then the year.")]
	else:
		paren = [P("("), P(who, "Author", "Author last name only, or the title when there is no author. Two authors joined with &; three or more, the first author plus et al.", italic=italic),
			P(", " + year, "Year", "Comma, then the year.")]
	if page:
		paren.append(P(", " + page_label(page), "Page", "Comma, then p. for one page or pp. for a range."))
	paren.append(P(")"))
	narr_who = who.replace(" & ", " and ")
	narr = [P(narr_who, "Author in your sentence", "Use the name as part of your sentence. Two authors are joined with the word and.", italic=italic),
		P(f" ({year})", "Year", "Year in parentheses right after the name.")]
	return [
		Output("apa_parenthetical", "In-text citation, parenthetical", paren, tips=["The whole citation sits inside one set of parentheses, at the end of the sentence before the period."]),
		Output("apa_narrative", "In-text citation, narrative", narr, tips=["Example: Smith (2020) found that..."]),
	]


def apa_editors(eds: list[Name]) -> str:
	f = [e.last if e.is_org else f"{e.initials()} {e.last}" for e in eds]
	t = f[0] if len(f) == 1 else (f"{f[0]} & {f[1]}" if len(f) == 2 else ", ".join(f[:-1]) + ", & " + f[-1])
	return t + editors_count(eds, " (Ed.)", " (Eds.)")


def apa_x(st: str, s: Source) -> list[Output]:
	p: list[Part] = []
	yr = s.year or "n.d."
	dated = st in ("news", "video", "podcast")
	date_txt = s.date.apa() if (dated and s.date) else yr
	date_rule = ("Year, comma, then month and day, all in parentheses, followed by a period." if dated and s.date and s.date.month
		else "Year in parentheses, followed by a period.")
	tips = ["Put this on your References page: double spaced, alphabetical, with a half-inch hanging indent. A hanging indent means the first line starts at the margin and the lines under it are pushed in."]

	if st == "ai":
		p += [P(end_with(s.publisher, ".") + " ", "Author", "The company that makes the tool is the author, followed by a period."),
			P(f"({yr}). ", "Year", "Year of the version you used, in parentheses, then a period."),
			P(s.title, "Tool name", "Italicize the name of the tool.", italic=True)]
		if s.version:
			p.append(P(f" ({s.version})", "Version", "The version in parentheses, not italic."))
		p += [P(" [Large language model]. ", "Description", "A short description in square brackets, then a period."),
			P(s.url, "URL", "The web address of the tool. No period after it.")]
		tips.append("APA also asks you to put the prompt you used in your paper's text, and to include long AI responses in an appendix.")
		return [Output("apa_reference", "Reference list entry", p, tips=tips)] + apa_intext(s.publisher, False, yr, "")

	title_italic = st in ("video", "report", "thesis")
	if s.authors:
		t, r = apa_author_text(s.authors)
		if st == "podcast":
			t = t + editors_count(s.authors, " (Host).", " (Hosts).")
			r += " For a podcast, add (Host) after the host's name."
		p.append(P(t + " ", "Authors", r))
		p.append(P(f"({date_txt}). ", "Date", date_rule))

	def title_part(text: str, after: str) -> Part:
		if title_italic:
			return P(text, "Title", "Italicize the title. " + SENTENCE_CASE, italic=True)
		return P(end_with(text, ".") + " " if after == "." else text, "Title", "Title in plain text, not italic. " + SENTENCE_CASE)

	if not s.authors:
		if title_italic:
			p += [P(s.title, "Title", NO_AUTHOR_NOTE + " Italicize it.", italic=True), P(". ")]
		else:
			p.append(P(end_with(s.title, ".") + " ", "Title", NO_AUTHOR_NOTE))
		p.append(P(f"({date_txt}). ", "Date", date_rule))

	if st == "chapter":
		p.append(P(end_with(s.title, ".") + " ", "Chapter title", "Chapter title in plain text, followed by a period. " + SENTENCE_CASE))
		p.append(P(f"In {apa_editors(s.editors)}, ", "Editors", "The word In, then editors' initials before their last names, then (Ed.) or (Eds.), then a comma."))
		p.append(P(s.container, "Book title", "Italicize the book title.", italic=True))
		bits = [f"{ordinal(s.edition)} ed." for _ in [0] if s.edition] + ([page_label(s.pages)] if s.pages else [])
		if bits:
			p.append(P(f" ({', '.join(bits)})", "Edition and pages", "In parentheses: the edition if any, then pp. and the chapter's page range."))
		p.append(P(". "))
		p.append(P(end_with(s.publisher, ".") + " ", "Publisher", "Publisher, followed by a period."))
		if s.doi:
			p.append(P(s.doi, "DOI or URL", "The DOI as a link. No period after it."))
	elif st == "news":
		if s.authors:
			p.append(P(end_with(s.title, ".") + " ", "Article title", "Headline in plain text, followed by a period. " + SENTENCE_CASE))
		p.append(P(s.container, "Publication name", "Italicize the newspaper or magazine name.", italic=True))
		if s.pages:
			p.append(P(f", {s.pages}.", "Page", "For print: a comma, then the page, then a period."))
		else:
			p.append(P("."))
		if s.url:
			p.append(P(f" {s.url}", "URL", "For online articles, the URL. No period after it."))
	elif st == "video":
		if s.authors:
			p.append(P(s.title, "Video title", "Italicize the video title. " + SENTENCE_CASE, italic=True))
		p.append(P(" [Video]. ", "Description", "The word Video in square brackets, then a period."))
		p.append(P(end_with(s.container, ".") + " ", "Platform", "The platform, such as YouTube, followed by a period."))
		p.append(P(s.url, "URL", "The URL. No period after it."))
	elif st == "podcast":
		if s.authors:
			ep = f" (No. {s.episode})" if s.episode else ""
			p.append(P(s.title + ep, "Episode title", "Episode title in plain text, then the episode number in parentheses if there is one."))
		elif s.episode:
			p.append(P(f"(No. {s.episode})", "Episode number", "The episode number in parentheses."))
		p.append(P(" [Audio podcast episode]. ", "Description", "Audio podcast episode in square brackets, then a period."))
		p.append(P(s.container, "Podcast name", "The word In, then the podcast name in italics.", italic=True))
		p.insert(len(p) - 1, P("In "))
		p.append(P(". "))
		if s.publisher:
			p.append(P(end_with(s.publisher, ".") + " ", "Production company", "The production company, followed by a period."))
		if s.url:
			p.append(P(s.url, "URL", "The URL. No period after it."))
	elif st == "report":
		if s.authors:
			p.append(P(s.title, "Report title", "Italicize the report title. " + SENTENCE_CASE, italic=True))
		if s.report_number:
			p.append(P(f" (Report No. {s.report_number})", "Report number", "The report number in parentheses, not italic."))
		p.append(P(". "))
		author_org = s.authors[0].last if (len(s.authors) == 1 and s.authors[0].is_org) else ""
		if s.publisher and s.publisher != author_org:
			p.append(P(end_with(s.publisher, ".") + " ", "Publisher", "Publisher, followed by a period. Leave it out when it is the same as the author."))
		if s.url:
			p.append(P(s.url, "URL", "The URL. No period after it."))
	elif st == "thesis":
		if s.authors:
			p.append(P(s.title, "Title", "Italicize the title. " + SENTENCE_CASE, italic=True))
		published = bool(s.container or s.url)
		if published:
			p.append(P(f" [{thesis_label(s, 'apa')}, {s.publisher}]. ", "Type and university", THESIS_NOTE + " In square brackets, with the university after a comma, then a period."))
			if s.container:
				p.append(P(end_with(s.container, ".") + " ", "Database", "The database or archive, followed by a period."))
			if s.url:
				p.append(P(s.url, "URL", "The URL. No period after it."))
		else:
			p.append(P(f" [Unpublished {thesis_label(s, 'apa').lower()}]. ", "Type", "For an unpublished work: Unpublished and the type in square brackets, then a period."))
			p.append(P(end_with(s.publisher, "."), "University", "The university, followed by a period."))

	if s.authors:
		who = apa_surnames(s.authors, "&")
		who_italic = False
	else:
		who = convert_case(short_title(s.title), "title")
		who_italic = title_italic
		if not title_italic:
			who = f"{LQ}{who}{RQ}"
	return [Output("apa_reference", "Reference list entry", p, tips=tips)] + apa_intext(who, who_italic, yr, s.cite_page)


# ---------------------------------------------------------------------------
# MLA 9: newer source types
# ---------------------------------------------------------------------------


def mla_x(st: str, s: Source) -> list[Output]:
	p: list[Part] = []
	tips = ["Put this on your Works Cited page: double spaced, alphabetical, with a half-inch hanging indent."]
	if st == "ai":
		if s.prompt:
			p.append(P(f"{quoted(s.prompt, '')} prompt. ", "Prompt", "The prompt you typed, in quotation marks, then the word prompt and a period. Describe it briefly if it was long."))
		p.append(P(s.title, "Tool name", "Italicize the name of the tool.", italic=True))
		if s.version:
			p.append(P(f", {s.version} version", "Version", "Comma, the version, and the word version."))
		p.append(P(f", {s.publisher}, {s.date.mla() if s.date else ''}, {strip_scheme(s.url)}.", "Company, date, URL",
			"Comma, the company, comma, the date you used it as day, abbreviated month, year, comma, then the URL without https:// and a period."))
		who = short_q(s.prompt) if s.prompt else s.title
		intext = [P("("), P(who, "Short prompt", "A shortened version of the prompt in quotation marks, or the tool name.", italic=not s.prompt), P(")")]
		tips.append("MLA does not treat the AI tool as an author.")
		return [Output("mla_works_cited", "Works Cited entry", p, tips=tips),
			Output("mla_in_text", "In-text citation", intext, tips=["Place it at the end of the sentence, before the period."])]

	if s.authors:
		t, r = mla_author_text(s.authors)
		if st == "podcast":
			t = t.rstrip(".") + ", " + editors_count(s.authors, "host.", "hosts.")
			r += " For a podcast, add host after the name."
		p.append(P(t + " ", "Author", r))
	whole = st in ("report", "thesis")
	if whole:
		p += [P(s.title, "Title", "Italicize the title. " + TITLE_CASE, italic=True), P(". ")]
	else:
		p.append(P(quoted(s.title, ".") + " ", "Title", "Title in quotation marks, with the period inside the closing mark. " + TITLE_CASE))

	if st == "chapter":
		p.append(P(s.container, "Book title", "Italicize the book title, followed by a comma.", italic=True))
		eds = [e.natural() for e in s.editors]
		ed_txt = f"{eds[0]} et al." if len(eds) > 2 else series(eds)
		p.append(P(f", edited by {ed_txt}", "Editors", "Comma, edited by, then editors' names in normal order."))
		if s.edition:
			p.append(P(f", {ordinal(s.edition)} ed.", "Edition", "Comma, then the edition."))
		p.append(P(f", {s.publisher}, {s.year}", "Publisher and year", "Comma, publisher, comma, year."))
		if s.pages:
			p.append(P(f", {page_label(s.pages, '-')}", "Pages", "Comma, then pp. and the chapter's page range."))
		if s.doi:
			p.append(P(f", {s.doi}", "DOI or URL", "Comma, then the DOI."))
		p.append(P("."))
	elif st == "news":
		p.append(P(s.container, "Publication name", "Italicize the newspaper or magazine name.", italic=True))
		p.append(P(f", {s.date.mla() if s.date else ''}", "Date", "Comma, then the date as day, abbreviated month, year."))
		if s.pages:
			p.append(P(f", p. {s.pages}", "Page", "For print: comma, p., and the page."))
		if s.url:
			p.append(P(f", {strip_scheme(s.url)}", "URL", "For online: comma, then the URL without https://."))
		p.append(P("."))
		if s.accessed:
			p.append(P(f" Accessed {s.accessed.mla()}.", "Access date", "Accessed and the date you read it, then a period."))
	elif st == "video":
		p.append(P(s.container, "Platform", "Italicize the platform, such as YouTube.", italic=True))
		p.append(P(f", {s.date.mla() if s.date else ''}, {strip_scheme(s.url)}.", "Date and URL", "Comma, the date posted, comma, the URL without https://, then a period."))
		if s.accessed:
			p.append(P(f" Accessed {s.accessed.mla()}.", "Access date", "Accessed and the date you watched it, then a period."))
	elif st == "podcast":
		p.append(P(s.container, "Podcast name", "Italicize the podcast name.", italic=True))
		if s.episode:
			p.append(P(f", episode {s.episode}", "Episode number", "Comma, the word episode, and the number."))
		if s.publisher:
			p.append(P(f", {s.publisher}", "Production company", "Comma, then the production company."))
		p.append(P(f", {s.date.mla() if s.date else ''}", "Date", "Comma, then the release date."))
		if s.url:
			p.append(P(f", {strip_scheme(s.url)}", "URL", "Comma, then the URL without https://."))
		p.append(P("."))
	elif st == "report":
		bits = ", ".join(x for x in [s.publisher, s.year] if x)
		p.append(P(bits, "Publisher and year", "Publisher, comma, then the year."))
		if s.url:
			p.append(P(f", {strip_scheme(s.url)}", "URL", "Comma, then the URL without https://."))
		p.append(P("."))
	elif st == "thesis":
		p.append(P(f"{s.year}. ", "Year", "The year, then a period."))
		p.append(P(f"{s.publisher}, {thesis_label(s, 'mla')}.", "University and type", "The university, a comma, then the type, such as PhD dissertation, and a period."))
		if s.container:
			p += [P(" "), P(s.container, "Database", "Italicize the database name.", italic=True)]
			p.append(P(f", {strip_scheme(s.url)}." if s.url else ".", "URL" if s.url else "", "Comma, the URL without https://, then a period." if s.url else ""))
		elif s.url:
			p.append(P(f" {strip_scheme(s.url)}.", "URL", "The URL without https://, then a period."))

	if s.authors:
		who, it = mla_surnames(s.authors), False
	else:
		who, it = (short_title(s.title), True) if whole else (short_q(s.title), False)
	intext = [P("("), P(who, "Author", "Author last name, or a shortened title when there is no author.", italic=it)]
	if s.cite_page:
		intext.append(P(" " + range_text(s.cite_page, "-"), "Page", "A space, then the page number. No comma and no p."))
	intext.append(P(")"))
	return [Output("mla_works_cited", "Works Cited entry", p, tips=tips),
		Output("mla_in_text", "In-text citation", intext, tips=["Place it at the end of the sentence, before the period."])]


# ---------------------------------------------------------------------------
# Chicago 18 and Turabian 9 notes and bibliography: newer source types
# ---------------------------------------------------------------------------


def chi_bib_author(names: list[Name], turabian: bool) -> str:
	bib_max, bib_keep = (10, 7) if turabian else (6, 3)
	if len(names) == 1:
		return names[0].inverted()
	if len(names) == 2:
		return f"{names[0].inverted()}, and {names[1].natural()}"
	if len(names) <= bib_max:
		return series([names[0].inverted()] + [n.natural() for n in names[1:]])
	return names[0].inverted() + ", " + ", ".join(n.natural() for n in names[1:bib_keep]) + ", et al."


def chi_note_author(names: list[Name], turabian: bool) -> str:
	nat = [n.natural() for n in names]
	return f"{nat[0]} et al." if len(nat) > (3 if turabian else 2) else series(nat)


def chi_short_author(names: list[Name], turabian: bool) -> str:
	lasts = [n.last for n in names]
	return f"{lasts[0]} et al." if len(lasts) > (3 if turabian else 2) else series(lasts)


CHI_AUTHOR_NOTE = "Bibliography: first author last name first, the rest first name first, ending with a period."
CHI_NOTE_AUTHOR = "Note: names in normal order, first name first, followed by a comma."


def chicago_x(st: str, s: Source, turabian: bool = False) -> list[Output]:
	name = "Turabian" if turabian else "Chicago"
	page = range_text(s.cite_page, EN_DASH) if s.cite_page else ""
	dt = s.date.long_us() if s.date else "n.d."
	where = f"{s.place}: " if (turabian and s.place) else ""

	if st == "ai":
		n = [P("Text generated by ", "Opening", "Begin with Text generated by."),
			P(s.title + (f", {s.version}" if s.version else ""), "Tool", "The tool's name, and its version if you know it."),
			P(f", {s.publisher}, {dt}, {s.url}.", "Company, date, URL", "Comma, the company, comma, the date you used it, comma, the URL, then a period.")]
		tips = [f"{name} cites AI output in a note only. Do not add it to your bibliography.",
			"If you quote your prompt, put it in your sentence or in the note, like this: Text generated by ChatGPT in response to the prompt \u201c...\u201d"]
		if s.prompt:
			n.insert(2, P(f" in response to the prompt {quoted(s.prompt, ',')}", "Prompt", "Optional: in response to the prompt, then your prompt in quotation marks."))
			n[-1] = P(f" {s.publisher}, {dt}, {s.url}.", "Company, date, URL", "The company, comma, the date you used it, comma, the URL, then a period.")
		return [Output("chicago_note", "Footnote", n, tips=tips)]

	# Bibliography
	b: list[Part] = []
	has_auth = bool(s.authors)
	if has_auth:
		a = chi_bib_author(s.authors, turabian)
		if st == "podcast":
			a += editors_count(s.authors, ", host", ", hosts")
		b.append(P(end_with(a, ".") + " ", "Author", CHI_AUTHOR_NOTE))
	elif st == "news":
		b += [P(s.container, "Publication as author", "No author: start with the newspaper or magazine name in italics.", italic=True), P(". ")]
	note_auth = (chi_note_author(s.authors, turabian) + (", host" if st == "podcast" else "") + ", ") if has_auth else ""
	n: list[Part] = [P(note_auth, "Author", CHI_NOTE_AUTHOR)] if has_auth else []
	whole = st in ("report",)

	if whole:
		b += [P(s.title, "Title", "Italicize the title. " + TITLE_CASE, italic=True), P(". ")]
		n += [P(s.title, "Title", "Italicize the title.", italic=True)]
	else:
		b.append(P(quoted(s.title, ".") + " ", "Title", "Title in quotation marks with the period inside. " + TITLE_CASE))
		n.append(P(quoted(s.title, ",") + (" " if st != "thesis" else ""), "Title", "Title in quotation marks with the comma inside." if st != "thesis" else "Title in quotation marks."))
		if st == "thesis":
			n[-1] = P(f"{LQ}{s.title}{RQ} ", "Title", "Title in quotation marks.")

	if st == "chapter":
		eds = series([e.natural() for e in s.editors])
		b += [P("In "), P(s.container, "Book title", "In, then the book title in italics.", italic=True)]
		b.append(P(f", edited by {eds}", "Editors", "Comma, edited by, and the editors' names in normal order."))
		if s.edition:
			b.append(P(f", {ordinal(s.edition)} ed.", "Edition", "Comma, then the edition, like 2nd ed."))
		if turabian and s.pages:
			b.append(P(f", {range_text(s.pages, EN_DASH)}", "Pages", "Comma, then the chapter's page range."))
		sep = " " if b[-1].text.endswith(".") else ". "
		b.append(P(f"{sep}{where}{s.publisher}, {s.year}.", "Publication facts", ("City, colon, " if where else "") + "publisher, comma, year, then a period."))
		if s.doi:
			b.append(P(f" {s.doi}.", "DOI or URL", "The DOI or URL, then a period."))
		ed = "ed."  # in notes, ed. means "edited by", whatever the number of editors
		n += [P("in "), P(s.container, "Book title", "in, then the book title in italics.", italic=True),
			P(f", {ed} {eds}" + (f", {ordinal(s.edition)} ed." if s.edition else "") + f" ({where}{s.publisher}, {s.year})", "Editors and publication facts",
				"Comma, ed. and the editors, then publisher and year in parentheses.")]
		if page:
			n.append(P(f", {page}", "Page", "Comma, then the page."))
		n.append(P("."))
	elif st == "news":
		if has_auth:
			b += [P(s.container, "Publication name", "Italicize the newspaper or magazine name.", italic=True), P(f", {dt}.", "Date", "Comma, month day comma year, then a period.")]
		else:
			b.append(P(f"{dt}.", "Date", "The date, then a period."))
		if s.url:
			b.append(P(f" {s.url}.", "URL", "The URL, then a period."))
		n += [P(s.container, "Publication name", "Italicize the newspaper or magazine name.", italic=True), P(f", {dt}", "Date", "Comma, then the date.")]
		if s.pages:
			n.append(P(f", {s.pages}", "Page", "For print: comma, then the page."))
		if s.url:
			n.append(P(f", {s.url}", "URL", "Comma, then the URL."))
		n.append(P("."))
	elif st == "video":
		b.append(P(f"{s.container} video, {dt}. {s.url}.", "Platform, date, URL", "The platform and the word video, comma, the date posted, a period, then the URL and a period."))
		n.append(P(f"{s.container} video, {dt}, {s.url}.", "Platform, date, URL", "The platform and the word video, comma, the date, comma, the URL, then a period."))
	elif st == "podcast":
		b.append(P(s.container, "Podcast name", "Italicize the podcast name.", italic=True))
		if s.episode:
			b.append(P(f", episode {s.episode}", "Episode", "Comma, episode, and the number."))
		b.append(P(". " + (f"{s.publisher}, " if s.publisher else "") + f"{dt}. Podcast" + (f". {s.url}." if s.url else "."), "Publisher, date, URL",
			"A period, the production company and a comma if known, the date, a period, the word Podcast, then the URL."))
		n.append(P(s.container, "Podcast name", "Italicize the podcast name.", italic=True))
		n.append(P((f", episode {s.episode}" if s.episode else "") + (f", {s.publisher}" if s.publisher else "") + f", {dt}, podcast" + (f", {s.url}." if s.url else "."),
			"Episode, date, URL", "Commas between the episode, production company, date, the word podcast, and the URL, then a period."))
	elif st == "report":
		if s.report_number:
			b.append(P(f"Report No. {s.report_number}. ", "Report number", "Report No. and the number, then a period."))
		pub = s.publisher or (s.authors[0].last if s.authors else "")
		b.append(P(f"{where}{pub}, {s.year}.", "Publication facts", "Publisher, comma, year, then a period."))
		if s.url:
			b.append(P(f" {s.url}.", "URL", "The URL, then a period."))
		n.append(P((f", Report No. {s.report_number}" if s.report_number else "") + f" ({where}{pub}, {s.year})", "Report number and publication facts",
			"Comma and the report number if any, then publisher and year in parentheses."))
		if page:
			n.append(P(f", {page}", "Page", "Comma, then the page."))
		if s.url:
			n.append(P(f", {s.url}", "URL", "Comma, then the URL."))
		n.append(P("."))
	elif st == "thesis":
		b.append(P(f"{thesis_label(s, 'chicago')}, {s.publisher}, {s.year}.", "Type, university, year", THESIS_NOTE + " Then the university, comma, year, period."))
		if s.container:
			b.append(P(f" {end_with(s.container, '.')}", "Database", "The database name, then a period."))
		if s.url:
			b.append(P(f" {s.url}.", "URL", "The URL, then a period."))
		n.append(P(f"({thesis_label(s, 'chicago')}, {s.publisher}, {s.year})", "Type, university, year", "In parentheses: the type, the university, and the year."))
		if page:
			n.append(P(f", {page}", "Page", "Comma, then the page."))
		if s.url:
			n.append(P(f", {s.url}", "URL", "Comma, then the URL."))
		n.append(P("."))
	if b and not b[-1].text.rstrip().endswith("."):
		b[-1].text = end_with(b[-1].text, ".")

	# Short note
	sh: list[Part] = []
	if has_auth:
		sh.append(P(chi_short_author(s.authors, turabian) + ", ", "Author last name", "Last name only, followed by a comma."))
	st_title = short_title(s.title)
	if whole:
		sh.append(P(st_title, "Short title", "Shortened title, up to four words, in italics.", italic=True))
		sh.append(P(f", {page}." if page else ".", "Page" if page else "", "Comma, then the page, then a period." if page else ""))
	elif page:
		sh += [P(f"{LQ}{st_title},{RQ} ", "Short title", "Shortened title in quotation marks with a comma inside."), P(f"{page}.", "Page", "The page, then a period.")]
	else:
		sh.append(P(f"{LQ}{st_title}.{RQ}", "Short title", "Shortened title in quotation marks with the period inside."))

	return [
		Output("chicago_bibliography", "Bibliography entry", b, tips=["Alphabetical, with a half-inch hanging indent."]),
		Output("chicago_note", "Footnote, first time you cite this source", n, tips=["In Word, insert the footnote with Alt+Control+F, then paste this text."]),
		Output("chicago_short_note", "Footnote, later times you cite this source", sh, tips=[f"{name} prefers this shorter form over Ibid."]),
	]


# ---------------------------------------------------------------------------
# Chicago 18 and Turabian 9, author-date (every source type)
# ---------------------------------------------------------------------------


def author_date(st: str, s: Source, turabian: bool = False) -> list[Output]:
	name = "Turabian" if turabian else "Chicago"
	yr = s.year or "n.d."
	page = range_text(s.cite_page, EN_DASH) if s.cite_page else ""
	where = f"{s.place}: " if (turabian and s.place) else ""
	md = ""
	if s.date and s.date.month:
		md = MONTHS[s.date.month - 1] + (f" {s.date.day}" if s.date.day else "")

	if st == "ai":
		t = [P("("), P(f"Text generated by {s.title}, {s.publisher}, {s.date.long_us() if s.date else yr}", "Tool, company, date",
			"Inside parentheses: Text generated by, the tool, the company, and the date you used it."), P(")")]
		return [Output("ad_in_text", "In-text citation", t, tips=[f"{name} cites AI output in your text only. Do not add it to your reference list."])]

	r: list[Part] = []
	has_auth = bool(s.authors)
	if has_auth:
		a = chi_bib_author(s.authors, turabian) + (editors_count(s.authors, ", host", ", hosts") if st == "podcast" else "")
		r.append(P(end_with(a, ".") + " ", "Author", "First author last name first, the rest first name first, then a period."))
	elif st == "website":
		r.append(P(end_with(s.container, ".") + " ", "Website owner", "No author: start with the website or organization name."))
	elif st == "news":
		r += [P(s.container, "Publication as author", "No author: start with the publication name in italics.", italic=True), P(". ")]
	r.append(P(f"{yr}. ", "Year", "The year right after the author, followed by a period. In author-date style, the year moves up front."))
	whole = st in ("book", "report")
	if whole:
		r += [P(s.title, "Title", "Italicize the title. " + TITLE_CASE, italic=True), P(". ")]
	else:
		r.append(P(quoted(s.title, ".") + " ", "Title", "Title in quotation marks with the period inside. " + TITLE_CASE))

	if st == "book":
		if s.edition:
			r.append(P(f"{ordinal(s.edition)} ed. ", "Edition", "The edition, then a space."))
		r.append(P(f"{where}{s.publisher}.", "Publisher", ("City, colon, " if where else "") + "publisher, then a period."))
		if s.doi:
			r.append(P(f" {s.doi}.", "DOI or URL", "The DOI or URL, then a period."))
	elif st == "journal":
		r.append(P(s.container, "Journal name", "Italicize the journal name.", italic=True))
		r.append(P(f" {s.volume}" + (f" ({s.issue})" if s.issue else "") + f": {range_text(s.pages, EN_DASH)}.", "Volume, issue, pages",
			"A space, the volume, a space and the issue in parentheses, a colon, then the page range and a period."))
		if s.doi:
			r.append(P(f" {s.doi}.", "DOI", "The DOI as a link, then a period."))
	elif st == "website":
		if has_auth:
			r.append(P(end_with(s.container, ",") + " ", "Website name", "Website name, then a comma."))
		if md:
			r.append(P(f"{md}. ", "Month and day", "Month and day, then a period. The year is already up front."))
		elif s.accessed:
			r.append(P(f"Accessed {s.accessed.long_us()}. ", "Access date", "No date: write Accessed and the date you viewed it."))
		r.append(P(f"{s.url}.", "URL", "The URL, then a period."))
	elif st == "chapter":
		eds = series([e.natural() for e in s.editors])
		r += [P("In "), P(s.container, "Book title", "In, then the book title in italics.", italic=True), P(f", edited by {eds}", "Editors", "Comma, edited by, and the editors.")]
		if s.edition:
			r.append(P(f", {ordinal(s.edition)} ed.", "Edition", "Comma, then the edition."))
		if turabian and s.pages:
			r.append(P(f", {range_text(s.pages, EN_DASH)}", "Pages", "Comma, then the chapter's pages."))
		sep = " " if r[-1].text.endswith(".") else ". "
		r.append(P(f"{sep}{where}{s.publisher}.", "Publisher", "Then the publisher and a period."))
		if s.doi:
			r.append(P(f" {s.doi}.", "DOI", "The DOI or URL, then a period."))
	elif st == "news":
		if has_auth:
			r += [P(s.container, "Publication name", "Italicize the publication name.", italic=True), P(f", {md}." if md else ".", "Month and day", "Comma, then month and day.")]
		else:
			r.append(P(f"{md}." if md else "", "Month and day", "The month and day, then a period."))
		if s.url:
			r.append(P(f" {s.url}.", "URL", "The URL, then a period."))
	elif st == "video":
		r.append(P(f"{s.container} video" + (f", {md}" if md else "") + f". {s.url}.", "Platform, date, URL", "The platform and the word video, comma, month and day, a period, then the URL."))
	elif st == "podcast":
		r.append(P(s.container, "Podcast name", "Italicize the podcast name.", italic=True))
		r.append(P((f", episode {s.episode}" if s.episode else "") + ". " + (f"{s.publisher}. " if s.publisher else "") + "Podcast" + (f", {md}" if md else "") + "." + (f" {s.url}." if s.url else ""),
			"Episode, date, URL", "Episode number, production company, the word Podcast with the month and day, then the URL."))
	elif st == "report":
		if s.report_number:
			r.append(P(f"Report No. {s.report_number}. ", "Report number", "Report No. and the number, then a period."))
		pub = s.publisher or (s.authors[0].last if s.authors else "")
		r.append(P(f"{where}{pub}.", "Publisher", "Publisher, then a period."))
		if s.url:
			r.append(P(f" {s.url}.", "URL", "The URL, then a period."))
	elif st == "thesis":
		r.append(P(f"{thesis_label(s, 'chicago')}, {s.publisher}.", "Type and university", THESIS_NOTE))
		if s.url:
			r.append(P(f" {s.url}.", "URL", "The URL, then a period."))

	if has_auth:
		lasts = [n.last for n in s.authors]
		limit = 3 if turabian else 2
		who, it = (f"{lasts[0]} et al." if len(lasts) > limit else series(lasts)), False
	elif st in ("website",):
		who, it = s.container, False
	elif st == "news":
		who, it = s.container, True
	else:
		who, it = (short_title(s.title), True) if whole else (short_q(s.title), False)
	t = [P("("), P(who, "Author", "Author last names. " + ("Four or more authors" if turabian else "Three or more authors") + ": the first author and et al.", italic=it),
		P(f" {yr}", "Year", "A space and the year. No comma between author and year.")]
	if page:
		t.append(P(f", {page}", "Page", "Comma, then the page."))
	t.append(P(")"))
	return [Output("ad_reference", "Reference list entry", r, tips=["Put this in your References list: alphabetical, with a half-inch hanging indent."]),
		Output("ad_in_text", "In-text citation", t, tips=["Example: (Smith 2020, 45). Place it before the period."])]


# ---------------------------------------------------------------------------
# ASA 7: newer source types
# ---------------------------------------------------------------------------


def asa_x(st: str, s: Source) -> list[Output]:
	p: list[Part] = []
	yr = s.year or "n.d."
	md = s.date.long_us().replace(f", {s.date.year}", "") if (s.date and s.date.month) else ""
	tips = ["Put this on your REFERENCES page: double spaced, alphabetical, with a half-inch hanging indent."]
	if st == "ai":
		p += [P(end_with(s.publisher, ".") + " ", "Company", "The company that makes the tool, then a period."), P(f"{yr}. ", "Year", "The year, then a period."),
			P(s.title + (f" ({s.version})" if s.version else ""), "Tool", "Italicize the tool name. Add the version in parentheses.", italic=True),
			P(". Large language model. ", "Description", "Then Large language model and a period.")]
		if s.date:
			p.append(P(f"Accessed {s.date.long_us()}. ", "Date used", "Accessed and the date you used it."))
		p.append(P(f"{s.url}.", "URL", "The URL, then a period."))
		tips.append("ASA has not published official rules for AI tools. This follows common practice, so check with your instructor.")
		return [Output("asa_reference", "References entry", p, tips=tips),
			Output("asa_in_text", "In-text citation", [P("("), P(s.publisher, "Company", "The company name."), P(f" {yr}", "Year", "A space and the year."), P(")")], tips=[])]

	if s.authors:
		names = s.authors
		t = names[0].inverted() if len(names) == 1 else (f"{names[0].inverted()}, and {names[1].natural()}" if len(names) == 2 else series([names[0].inverted()] + [n.natural() for n in names[1:]]))
		p.append(P(end_with(t, ".") + " ", "Authors", "First author last name first, the rest first name first, every author listed, ending with a period."))
	whole = st in ("report",)
	title_parts = ([P(s.title, "Title", "Italicize the title. " + TITLE_CASE, italic=True), P(". ")] if whole
		else [P(quoted(s.title, ".") + " ", "Title", "Title in quotation marks with the period inside. " + TITLE_CASE)])
	if s.authors:
		p.append(P(f"{yr}. ", "Year", "The year, then a period."))
		p += title_parts
	else:
		title_parts[0].note = NO_AUTHOR_NOTE + " " + title_parts[0].note
		p += title_parts
		p.append(P(f"{yr}. ", "Year", "The year, then a period."))
	if st == "chapter":
		pp = f"Pp. {range_text(s.pages, EN_DASH)} in " if s.pages else "In "
		p += [P(pp, "Pages", "Pp., the chapter's page range, and the word in."), P(s.container, "Book title", "Italicize the book title.", italic=True),
			P(f", edited by {series([e.natural() for e in s.editors])}. ", "Editors", "Comma, edited by, the editors, then a period.")]
		p.append(P(f"{s.place}: {s.publisher}." if s.place else f"{s.publisher}.", "Publisher", "City, colon, publisher, then a period."))
	elif st == "news":
		p += [P(s.container, "Publication name", "Italicize the publication name.", italic=True), P(f", {md}" if md else "", "Month and day", "Comma, then month and day.")]
		if s.pages:
			p.append(P(f", p. {s.pages}", "Page", "Comma, p., and the page."))
		p.append(P("."))
		if s.url:
			p.append(P(f" {s.url}.", "URL", "The URL, then a period."))
	elif st == "video":
		p.append(P(f"{s.container} video" + (f", {md}" if md else "") + f". {s.url}.", "Platform, date, URL", "The platform and video, the month and day, then the URL."))
	elif st == "podcast":
		p += [P(s.container, "Podcast name", "Italicize the podcast name.", italic=True)]
		p.append(P((f", episode {s.episode}" if s.episode else "") + "." + (f" {s.publisher}." if s.publisher else "") + (f" {s.url}." if s.url else ""),
			"Episode and URL", "Comma and the episode number, the production company, then the URL."))
	elif st == "report":
		if s.report_number:
			p.append(P(f"Report No. {s.report_number}. ", "Report number", "Report No. and the number."))
		pub = s.publisher or (s.authors[0].last if s.authors else "")
		p.append(P(f"{s.place}: {pub}." if s.place else f"{pub}.", "Publisher", "City, colon, publisher, then a period."))
		if s.url:
			p.append(P(f" {s.url}.", "URL", "The URL, then a period."))
	elif st == "thesis":
		p.append(P(f"{thesis_label(s, 'asa')}, {s.publisher}.", "Type and university", THESIS_NOTE))
		if s.url:
			p.append(P(f" {s.url}.", "URL", "The URL, then a period."))
	lasts = [n.last for n in s.authors]
	who = (series(lasts) if len(lasts) <= 3 else f"{lasts[0]} et al.") if lasts else (short_title(s.title) if whole else short_q(s.title))
	it = [P("("), P(who, "Author", "Author last names. Four or more: first author and et al."), P(f" {yr}", "Year", "A space and the year.")]
	if s.cite_page:
		it.append(P(f":{range_text(s.cite_page, '-')}", "Page", "A colon right after the year, then the page."))
	it.append(P(")"))
	return [Output("asa_reference", "References entry", p, tips=tips), Output("asa_in_text", "In-text citation", it, tips=[])]


# ---------------------------------------------------------------------------
# Harvard (Cite Them Right): newer source types
# ---------------------------------------------------------------------------


def harvard_x(st: str, s: Source) -> list[Output]:
	p: list[Part] = []
	yr = s.year or "no date"
	avail = (f" Available at: {s.url}" + (f" (Accessed: {s.accessed.long_uk()})" if s.accessed else "") + ".") if s.url else ""
	avail_note = "Available at, a colon, the URL, then Accessed and the date in round brackets."
	tips = ["Put this in your Reference list, in alphabetical order. Check your university's own Harvard guide."]
	if st == "ai":
		p += [P(f"{s.publisher} ", "Company", "The company that makes the tool."), P(f"({yr}) ", "Year", "Year in round brackets."),
			P(s.title, "Tool", "Italicize the tool name.", italic=True), P(f" ({s.version})" if s.version else "", "Version" if s.version else "", "The version in round brackets." if s.version else ""),
			P(f". Available at: {s.url} (Accessed: {s.date.long_uk() if s.date else ''}).", "URL and date", avail_note)]
		tips.append("Many universities ask you to cite AI output as a personal communication instead. Check your university's guidance.")
		return [Output("harvard_reference", "Reference list entry", p, tips=tips),
			Output("harvard_in_text", "In-text citation", [P("("), P(f"{s.publisher}, {yr}", "Company and year", "The company, comma, the year."), P(")")], tips=[])]

	if s.authors:
		h = [n.harvard() for n in s.authors]
		p.append(P((f"{h[0]} et al." if len(h) >= 4 else series(h, oxford=False)) + " ", "Authors", "Last name, comma, initials with no spaces. Four or more: the first author and et al."))
	whole = st in ("video", "report", "thesis")
	year_part = P(f"({yr}) ", "Year", "Year in round brackets, with no punctuation after.")
	lead = "" if s.authors else NO_AUTHOR_NOTE + " "
	if whole:
		title_part = P(s.title, "Title", lead + "Italicize the title. " + SENTENCE_CASE, italic=True)
	else:
		title_part = P(f"{LSQ}{s.title}{RSQ}", "Title", lead + "Title in single quotation marks. " + SENTENCE_CASE)
	if s.authors:
		# Author (Year) Title. or Author (Year) 'Title',
		p += [year_part, title_part, P(". " if whole else ", ")]
	else:
		# Title (Year) ... with no punctuation after the year
		p += [title_part, P(" "), year_part]
	if st == "chapter":
		eds = [e.harvard() for e in s.editors]
		p.append(P(f"in {series(eds, oxford=False)} ({editors_count(s.editors, 'ed.', 'eds')}) ", "Editors", "in, the editors' names like authors, then (ed.) or (eds)."))
		p += [P(s.container, "Book title", "Italicize the book title, then a period.", italic=True), P(". ")]
		if s.edition:
			p.append(P(f"{ordinal(s.edition)} edn. ", "Edition", "The edition, like 2nd edn."))
		p.append(P(f"{s.publisher}" + (f", {page_label(s.pages)}." if s.pages else "."), "Publisher and pages", "Publisher, comma, then pp. and the chapter pages."))
	elif st == "news":
		p += [P(s.container, "Publication name", "Italicize the publication name.", italic=True), P(f", {s.date.long_uk() if s.date else ''}" + (f", p. {s.pages}" if s.pages else "") + ".", "Date and page", "Comma, day month, comma, and the page for print.")]
		if avail:
			p.append(P(avail, "URL", avail_note))
	elif st == "video":
		p.append(P(avail.strip() or f"{s.container}.", "URL", avail_note))
	elif st == "podcast":
		p += [P(s.container, "Podcast name", "Italicize the podcast name.", italic=True), P(f", episode {s.episode}." if s.episode else ".", "Episode", "Comma and the episode number.")]
		if avail:
			p.append(P(avail, "URL", avail_note))
	elif st == "report":
		if s.report_number:
			p.append(P(f"{s.report_number}. ", "Report number", "The report number, then a period."))
		if s.publisher:
			p.append(P(end_with(s.publisher, "."), "Publisher", "Publisher, then a period."))
		if avail:
			p.append(P(avail, "URL", avail_note))
	elif st == "thesis":
		p.append(P(f"{thesis_label(s, 'harvard')}. {end_with(s.publisher, '.')}", "Type and university", THESIS_NOTE + " Then the university."))
		if avail:
			p.append(P(avail, "URL", avail_note))
	lasts = [n.last for n in s.authors]
	who = (f"{lasts[0]} et al." if len(lasts) >= 4 else series(lasts, oxford=False)) if lasts else (short_title(s.title) if whole else f"{LSQ}{short_title(s.title)}{RSQ}")
	it = [P("("), P(who, "Author", "Author last names, or the title if there is no author.", italic=not lasts and whole), P(f", {yr}", "Year", "Comma and the year.")]
	if s.cite_page:
		it.append(P(f", {page_label(s.cite_page)}", "Page", "Comma, p. and the page."))
	it.append(P(")"))
	return [Output("harvard_reference", "Reference list entry", p, tips=tips), Output("harvard_in_text", "In-text citation", it, tips=[])]


# ---------------------------------------------------------------------------
# AMA 11: newer source types
# ---------------------------------------------------------------------------


def vancouver_names(names: list[Name], limit: int, keep: int) -> str:
	v = [n.vancouver() for n in names]
	return ", ".join(v[:keep]) + ", et al" if len(v) > limit else ", ".join(v)


def ama_x(st: str, s: Source) -> list[Output]:
	if st == "ai":
		ver = f"{s.version}; " if s.version else ""
		stmt = [P(f"This work used {s.title} ({ver}{s.publisher}) on {s.date.long_us() if s.date else ''} to ", "Statement", "Name the tool, its version and company in parentheses, and the date."),
			P("[describe what you used it for].", "Your description", "Replace the brackets with what you used it for, such as editing or summarizing.")]
		return [Output("ama_statement", "Methods or Acknowledgments statement", stmt, tips=[
			"AMA does not list AI tools as references or authors. Describe how you used the tool in your Methods or Acknowledgments section instead."])]

	p: list[Part] = [P("1. ", "Reference number", "The source's number, a period, and a space.")]
	if s.authors:
		p.append(P(end_with(vancouver_names(s.authors, 6, 3), ".") + " ", "Authors", "Last name and initials with no periods. More than six: the first three and et al."))
	whole = st in ("report", "thesis")
	if whole:
		p += [P(s.title, "Title", "Italicize the title, then a period. " + TITLE_CASE, italic=True), P(". ")]
	else:
		p.append(P(end_with(s.title, ".") + " ", "Title", "Title in plain text, then a period. " + SENTENCE_CASE))
	pub_acc = (f"Published {s.date.long_us()}. " if s.date else "") + (f"Accessed {s.accessed.long_us()}. " if s.accessed else "")
	if st == "chapter":
		eds = vancouver_names(s.editors, 6, 3) + (", ed. " if len(s.editors) == 1 else ", eds. ")
		p.append(P(f"In: {eds}", "Editors", "In, a colon, the editors like authors, then ed. or eds."))
		p += [P(s.container, "Book title", "Italicize the book title, then a period.", italic=True), P(". ")]
		if s.edition:
			p.append(P(f"{ordinal(s.edition)} ed. ", "Edition", "The edition, like 2nd ed."))
		p.append(P(f"{s.publisher}; {s.year}" + (f":{range_text(s.pages, '-')}." if s.pages else "."), "Publisher, year, pages", "Publisher, semicolon, year, colon, then the chapter pages."))
	elif st == "news":
		p += [P(s.container, "Publication name", "Italicize the publication name, then a period.", italic=True), P(". ")]
		if s.url:
			p.append(P(pub_acc + s.url, "Dates and URL", "Published and the date, Accessed and the date, then the URL with no period."))
		else:
			p.append(P(f"{s.date.long_us() if s.date else ''}" + (f":{s.pages}." if s.pages else "."), "Date and page", "The date, colon, then the page."))
	elif st in ("video", "podcast"):
		p.append(P(end_with(s.container, ".") + " " + ("Podcast. " if st == "podcast" else ""), "Platform", "The platform or podcast name, then a period."))
		p.append(P(pub_acc + s.url, "Dates and URL", "Published and the date, Accessed and the date, then the URL with no period."))
	elif st == "report":
		pub = s.publisher or (s.authors[0].last if s.authors else "")
		p.append(P(f"{pub}; {s.year}. " + (f"{s.report_number}. " if s.report_number else ""), "Publisher and year", "Publisher, semicolon, year, period, then the report number."))
		if s.url:
			p.append(P((f"Accessed {s.accessed.long_us()}. " if s.accessed else "") + s.url, "URL", "Accessed and the date, then the URL."))
	elif st == "thesis":
		p.append(P(f"{thesis_label(s, 'ama')}. {s.publisher}; {s.year}.", "Type, university, year", THESIS_NOTE + " Then university, semicolon, year."))
	return [Output("ama_reference", "Reference list entry", p, tips=[NUMBER_TIP]),
		Output("ama_in_text", "In-text citation", [P("1", "Reference number", "The source's number as superscript.", sup=True)], tips=[])]


# ---------------------------------------------------------------------------
# IEEE: newer source types
# ---------------------------------------------------------------------------


def ieee_x(st: str, s: Source) -> list[Output]:
	p: list[Part] = [P("[1] ", "Reference number", "The source's number in square brackets, then a space.")]
	dt = s.date.ieee() if s.date else ""
	if st == "ai":
		p += [P(f"{s.publisher}, ", "Company", "The company, then a comma."), P(s.title, "Tool", "Italicize the tool name.", italic=True),
			P((f", {s.version}" if s.version else "") + f". {s.year}. [Online]. Available: {s.url}", "Version and URL", "The version, the year, then [Online]. Available: and the URL.")]
		return [Output("ieee_reference", "Reference list entry", p, tips=[NUMBER_TIP, "Treat the AI tool like software. Check whether your instructor wants it cited."]),
			Output("ieee_in_text", "In-text citation", [P("[1]", "Reference number", "The number in square brackets.")], tips=[])]
	if s.authors:
		f = [n.ieee() for n in s.authors]
		p.append(P((f"{f[0]} et al." if len(f) > 6 else series(f)) + ", ", "Authors", "Initials then last name, like J. A. Smith, then a comma."))
	p.append(P(quoted(s.title, ",") + " ", "Title", "Title in quotation marks with a comma inside."))
	online = f" [Online]. Available: {s.url}" if s.url else ""
	if st == "chapter":
		eds = series([e.ieee() for e in s.editors]) + editors_count(s.editors, ", Ed.", ", Eds.")
		p += [P("in "), P(s.container, "Book title", "in, then the book title in italics.", italic=True)]
		p.append(P((f", {ordinal(s.edition)} ed." if s.edition else "") + f", {eds} " + (f"{s.place}: " if s.place else "") + f"{s.publisher}, {s.year}" + (f", {page_label(s.pages)}." if s.pages else "."),
			"Editors and publication facts", "Edition, the editors with Ed. or Eds., city, colon, publisher, year, then pp. and the pages."))
	elif st == "news":
		p += [P(s.container, "Publication name", "Italicize the publication name.", italic=True), P(f", {dt}." + online, "Date and URL", "Comma, the date, a period, then [Online]. Available: and the URL.")]
	elif st in ("video", "podcast"):
		kind = "[Online Video]" if st == "video" else "[Podcast]"
		p.append(P(f"{s.container}" + (f", ep. {s.episode}" if s.episode else "") + f", {dt}. {kind}. Available: {s.url}" if s.url else f"{s.container}, {dt}.",
			"Platform, date, URL", f"The platform, the date, {kind}, then Available: and the URL."))
	elif st == "report":
		pub = s.publisher or (s.authors[0].last if s.authors else "")
		p.append(P(f"{pub}, " + (f"{s.place}, " if s.place else "") + (f"Rep. {s.report_number}, " if s.report_number else "") + f"{s.year}." + online,
			"Publisher, report number, year", "Publisher, city, Rep. and the number, the year, then the URL."))
	elif st == "thesis":
		p.append(P(f"{thesis_label(s, 'ieee')}, {s.publisher}, " + (f"{s.place}, " if s.place else "") + f"{s.year}." + online,
			"Type, university, year", THESIS_NOTE + " Then the university, city, and year."))
	return [Output("ieee_reference", "Reference list entry", p, tips=[NUMBER_TIP]),
		Output("ieee_in_text", "In-text citation", [P("[1]", "Reference number", "The number in square brackets.")], tips=[])]


# ---------------------------------------------------------------------------
# ACS: newer source types
# ---------------------------------------------------------------------------


def acs_x(st: str, s: Source) -> list[Output]:
	p: list[Part] = [P("(1) ", "Reference number", "The source's number in parentheses, then a space.")]
	dt = s.date.long_us() if s.date else ""
	acc = f" (accessed {s.accessed.iso()})" if s.accessed else ""
	if st == "ai":
		p += [P(f"{s.publisher}. ", "Company", "The company, then a period."), P(s.title, "Tool", "Italicize the tool name.", italic=True),
			P((f", {s.version}" if s.version else "") + f"; {s.year}. {s.url} (accessed {s.date.iso() if s.date else ''}).", "Version and URL", "The version, semicolon, the year, the URL, then the date you used it.")]
		return [Output("acs_reference", "Reference list entry", p, tips=[NUMBER_TIP, "ACS has limited guidance on AI. Check with your instructor."]),
			Output("acs_in_text", "In-text citation", [P("1", "Reference number", "The number as superscript.", sup=True)], tips=[])]
	if s.authors:
		p.append(P(end_with("; ".join(n.apa() for n in s.authors), ".") + " ", "Authors", "Last name, comma, initials. Semicolons between authors."))
	whole = st in ("report",)
	if whole:
		p += [P(s.title, "Title", "Italicize the title.", italic=True)]
	else:
		p.append(P(end_with(s.title, ".") + " ", "Title", "Title in plain text, then a period."))
	if st == "chapter":
		eds = "; ".join(e.apa() for e in s.editors) + editors_count(s.editors, ", Ed.", ", Eds.")
		p += [P("In "), P(s.container, "Book title", "In, then the book title in italics.", italic=True)]
		p.append(P((f", {ordinal(s.edition)} ed." if s.edition else "") + f"; {eds}; {s.publisher}" + (f": {s.place}" if s.place else "") + f", {s.year}" + (f"; pp {range_text(s.pages, EN_DASH)}." if s.pages else "."),
			"Editors and publication facts", "Semicolon, the editors with Ed. or Eds., semicolon, publisher, colon, city, comma, year, semicolon, pp and the pages."))
	elif st == "news":
		p += [P(s.container, "Publication name", "Italicize the publication name.", italic=True), P(f", {dt}" + (f", {s.pages}" if s.pages else "") + "." + (f" {s.url}{acc}." if s.url else ""), "Date and URL", "Comma, the date, the page, then the URL and access date.")]
	elif st == "video":
		p.append(P(f"{s.container}, {dt}. {s.url}{acc}.", "Platform, date, URL", "The platform, the date, the URL, then the access date in parentheses."))
	elif st == "podcast":
		p += [P(s.container, "Podcast name", "Italicize the podcast name.", italic=True), P(f" [Podcast], {dt}." + (f" {s.url}{acc}." if s.url else ""), "Date and URL", "Podcast in square brackets, the date, then the URL.")]
	elif st == "report":
		pub = s.publisher or (s.authors[0].last if s.authors else "")
		p.append(P((f"; {s.report_number}" if s.report_number else "") + f"; {pub}" + (f": {s.place}" if s.place else "") + f", {s.year}." + (f" {s.url}{acc}." if s.url else ""),
			"Report number and publisher", "Semicolon, the report number, semicolon, publisher, colon, city, comma, year."))
	elif st == "thesis":
		p.append(P(f"{thesis_label(s, 'acs')}, {s.publisher}, " + (f"{s.place}, " if s.place else "") + f"{s.year}.", "Type, university, year", THESIS_NOTE + " Then the university, city, and year."))
	return [Output("acs_reference", "Reference list entry", p, tips=[NUMBER_TIP]),
		Output("acs_in_text", "In-text citation", [P("1", "Reference number", "The number as superscript.", sup=True)], tips=[])]


# ---------------------------------------------------------------------------
# CSE 9 citation-sequence: newer source types
# ---------------------------------------------------------------------------


def cse_x(st: str, s: Source) -> list[Output]:
	p: list[Part] = [P("1. ", "Reference number", "The source's number, a period, and a space.")]
	dt = s.date.cse() if s.date else ""
	acc = f" [accessed {s.accessed.cse()}]" if s.accessed else ""
	if st == "ai":
		p.append(P(f"{s.publisher}. {s.title}." + (f" {s.version}" if s.version else "") + f" [software]. {s.year} [accessed {dt}]. {s.url}",
			"Company, tool, URL", "Company, the tool and version, software in square brackets, the year, the date you used it, then the URL."))
		return [Output("cse_reference", "Reference list entry", p, tips=[NUMBER_TIP, "CSE has limited guidance on AI. Check with your instructor."]),
			Output("cse_in_text", "In-text citation", [P("1", "Reference number", "The number as superscript.", sup=True)], tips=[])]
	if s.authors:
		p.append(P(end_with(vancouver_names(s.authors, 10, 10), ".") + " ", "Authors", "Last name and initials with no periods."))
	kind = {"video": " [video]", "podcast": " [podcast]", "thesis": f" [{thesis_label(s, 'cse')}]"}.get(st, "")
	p.append(P(s.title + kind + ". ", "Title", "Title in plain text, any description in square brackets, then a period. " + SENTENCE_CASE))
	place = f"{s.place}: " if s.place else ""
	if st == "chapter":
		eds = vancouver_names(s.editors, 10, 10) + editors_count(s.editors, ", editor. ", ", editors. ")
		p.append(P(f"In: {eds}{s.container}. " + (f"{ordinal(s.edition)} ed. " if s.edition else "") + f"{place}{s.publisher}; {s.year}." + (f" p. {range_text(s.pages, EN_DASH)}." if s.pages else ""),
			"Editors and book", "In, colon, the editors and editor or editors, the book title, the city, publisher, semicolon, year, then p. and the pages."))
	elif st == "news":
		p.append(P(f"{s.container}. {dt}" + (f":{s.pages}" if s.pages else "") + f"{acc}." + (f" {s.url}" if s.url else ""), "Publication and date", "The publication, the date as year month day, the page, then the URL."))
	elif st in ("video", "podcast"):
		p.append(P(f"{s.container}; {dt}{acc}. {s.url}" if s.url else f"{s.container}; {dt}.", "Platform, date, URL", "The platform, semicolon, the date, the access date, then the URL."))
	elif st == "report":
		pub = s.publisher or (s.authors[0].last if s.authors else "")
		p.append(P(f"{place}{pub}; {s.year}." + (f" Report No.: {s.report_number}." if s.report_number else "") + (f" {s.url}" if s.url else ""), "Publisher and year", "City, colon, publisher, semicolon, year, then the report number."))
	elif st == "thesis":
		p.append(P(f"{place}{s.publisher}; {s.year}." + (f" {s.url}" if s.url else ""), "University and year", "City, colon, the university, semicolon, the year."))
	return [Output("cse_reference", "Reference list entry", p, tips=[NUMBER_TIP]),
		Output("cse_in_text", "In-text citation", [P("1", "Reference number", "The number as superscript.", sup=True)], tips=[])]


# ---------------------------------------------------------------------------
# Title case conversion
# ---------------------------------------------------------------------------

SMALL_WORDS = {"a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet", "as", "at", "by", "in", "of", "off", "on", "per", "to", "up", "via", "vs", "from", "into", "with", "over"}
SENTENCE_STYLES = {"apa7", "harvard", "cse9"}


def title_case_mode(style: str, source_type: str, field_key: str = "title") -> str:
	"""Which case a style wants for a given title field: 'sentence' or 'title'."""
	if style in SENTENCE_STYLES:
		if style == "apa7" and field_key == "container" and source_type not in ("chapter",):
			return "title"  # journal and newspaper names keep title case
		return "sentence"
	if style in ("ama11", "ieee") and field_key == "title" and source_type in ("journal", "news", "chapter", "website", "video", "podcast"):
		return "sentence"
	return "title"


def _keep_as_is(word: str) -> bool:
	core = word.strip("\"'\u201c\u201d\u2018\u2019()[]")
	return (len(core) > 1 and core.isupper()) or any(c.isupper() for c in core[1:]) or any(c.isdigit() for c in core)


def convert_case(text: str, mode: str) -> str:
	"""Convert a title to sentence case or title case. Acronyms and words with
	inner capitals (iPhone, McDonald) are left alone. Proper nouns need a human check."""
	words = text.split(" ")
	out = []
	new_clause = True
	for i, w in enumerate(words):
		if not w:
			out.append(w)
			continue
		last = i == len(words) - 1
		if _keep_as_is(w):
			res = w
		elif mode == "sentence":
			res = w.lower()
			if new_clause:
				res = _cap(res)
		else:
			lw = w.lower()
			core = lw.strip("\"'\u201c\u201d\u2018\u2019()[]")
			if new_clause or last or core not in SMALL_WORDS:
				res = "-".join(_cap(x) for x in lw.split("-"))
			else:
				res = lw
		out.append(res)
		new_clause = w.endswith((":", "?", "!", "\u2014"))
	return " ".join(out)


def _cap(word: str) -> str:
	for i, c in enumerate(word):
		if c.isalpha():
			return word[:i] + c.upper() + word[i + 1:]
	return word


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

_BUILDERS = {
	"apa7": apa, "mla9": mla, "chicago18": chicago, "turabian9": turabian,
	"asa7": asa, "harvard": harvard, "ama11": ama, "ieee": ieee, "acs": acs, "cse9": cse,
}
_EXTRA = {
	"apa7": apa_x, "mla9": mla_x, "chicago18": chicago_x, "turabian9": lambda st, s: chicago_x(st, s, turabian=True),
	"asa7": asa_x, "harvard": harvard_x, "ama11": ama_x, "ieee": ieee_x, "acs": acs_x, "cse9": cse_x,
}
_AUTHOR_DATE = {"chicago18ad": False, "turabian9ad": True}
NUMBERED_STYLES = {"ama11": "{n}. ", "ieee": "[{n}] ", "acs": "({n}) ", "cse9": "{n}. "}
LIST_HEADINGS = {
	"apa7": "References", "mla9": "Works Cited", "chicago18": "Bibliography", "turabian9": "Bibliography",
	"chicago18ad": "References", "turabian9ad": "References", "asa7": "REFERENCES", "harvard": "Reference list",
	"ama11": "References", "ieee": "References", "acs": "References", "cse9": "References",
}
ENTRY_KEYS = ("apa_reference", "mla_works_cited", "chicago_bibliography", "ad_reference", "asa_reference",
	"harvard_reference", "ama_reference", "ieee_reference", "acs_reference", "cse_reference")


def _list_entry(self) -> Output | None:
	for o in self.outputs:
		if o.key in ENTRY_KEYS:
			return o
	return None


Result.list_entry = _list_entry


def build(style: str, source_type: str, values: dict[str, str], number: int | None = None) -> Result:
	if style not in _BUILDERS and style not in _AUTHOR_DATE:
		raise CitationError("", f"Unknown style: {style}")
	src = read_source(source_type, values)
	if style in _AUTHOR_DATE:
		outputs = author_date(source_type, src, turabian=_AUTHOR_DATE[style])
	elif source_type in BASE_TYPES:
		outputs = _BUILDERS[style](source_type, src)
	else:
		outputs = _EXTRA[style](source_type, src)
	if number is not None and style in NUMBERED_STYLES:
		fmt = NUMBERED_STYLES[style]
		for o in outputs:
			if o.key in ENTRY_KEYS and o.parts:
				o.parts[0].text = fmt.format(n=number)
			elif o.parts and o.parts[0].sup:
				o.parts[0].text = str(number)
			elif o.key == "ieee_in_text":
				o.parts[0].text = f"[{number}]"
	return Result(style, source_type, outputs)
