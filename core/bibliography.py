# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

"""The running bibliography: a saved list of sources.

Each item stores the source type and the raw field values, not formatted
text, so the whole list can be shown in whatever style is selected now.
No wx or NVDA imports here.
"""

from __future__ import annotations

import html
import json
import pathlib
import re
import time

try:
	from . import citationEngine as engine
except ImportError:
	import citationEngine as engine

DOUBLE_SPACED = {"apa7", "mla9", "asa7"}
BOLD_HEADING = {"apa7"}


def sort_key(text: str) -> str:
	t = re.sub(r"^[\W_]+", "", text.lower())
	return re.sub(r"^(the|a|an) ", "", t)


class Bibliography:
	def __init__(self, path: str | pathlib.Path | None):
		self.path = pathlib.Path(path) if path else None
		self.items: list[dict] = []
		self.load()

	# ------------------------------------------------------------- storage

	def load(self):
		if not self.path:
			return
		try:
			data = json.loads(self.path.read_text(encoding="utf-8"))
			self.items = [i for i in data.get("items", []) if isinstance(i, dict) and "source_type" in i]
		except (OSError, ValueError):
			self.items = []

	def save(self) -> bool:
		if not self.path:
			return True
		try:
			self.path.parent.mkdir(parents=True, exist_ok=True)
			tmp = self.path.with_suffix(".tmp")
			tmp.write_text(json.dumps({"version": 1, "items": self.items}, indent=2), encoding="utf-8")
			tmp.replace(self.path)
			return True
		except OSError:
			return False

	# ------------------------------------------------------------- editing

	def __len__(self):
		return len(self.items)

	def add(self, source_type: str, values: dict[str, str]):
		clean = {k: v for k, v in values.items() if v and v.strip()}
		self.items.append({"source_type": source_type, "values": clean, "added": time.time()})
		self.save()

	def remove(self, index: int) -> dict:
		item = self.items.pop(index)
		self.save()
		return item

	def move(self, index: int, offset: int) -> int:
		new = index + offset
		if 0 <= index < len(self.items) and 0 <= new < len(self.items):
			self.items[index], self.items[new] = self.items[new], self.items[index]
			self.save()
			return new
		return index

	def clear(self):
		self.items = []
		self.save()

	# ------------------------------------------------------------ rendering

	def render(self, style: str) -> tuple[list[tuple[int, engine.Output]], list[int]]:
		"""Entries in display order as (item index, Output), plus indexes of items
		this style leaves out of the list (such as AI output in Chicago)."""
		numbered = style in engine.NUMBERED_STYLES
		rows, skipped = [], []
		n = 0
		for i, item in enumerate(self.items):
			try:
				res = engine.build(style, item["source_type"], item["values"], number=(n + 1) if numbered else None)
			except engine.CitationError:
				skipped.append(i)
				continue
			entry = res.list_entry()
			if entry is None:
				skipped.append(i)
				continue
			n += 1
			rows.append((i, entry))
		if not numbered:
			rows.sort(key=lambda r: sort_key(r[1].plain()))
		return rows, skipped

	def heading(self, style: str) -> str:
		return engine.LIST_HEADINGS.get(style, "References")

	def page_html(self, style: str) -> str:
		rows, _ = self.render(style)
		spacing = "200%" if style in DOUBLE_SPACED else "100%"
		gap = "0" if style in DOUBLE_SPACED else "12pt"
		weight = "bold" if style in BOLD_HEADING else "normal"
		out = [f'<p style="text-align:center;font-weight:{weight};line-height:{spacing};margin:0 0 {gap} 0">{html.escape(self.heading(style))}</p>']
		for _i, entry in rows:
			out.append(f'<p style="margin:0 0 {gap} 0.5in;text-indent:-0.5in;line-height:{spacing}">{entry.html()}</p>')
		return "\n".join(out)

	def page_plain(self, style: str) -> str:
		rows, _ = self.render(style)
		return "\n\n".join([self.heading(style)] + [e.plain() for _i, e in rows])
