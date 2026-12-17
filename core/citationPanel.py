# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

# Scholastic Writing shared screen, used by both the NVDA add-on and the
# standalone app. Only wx is imported here. The host passes in:
#   announce(text): speaks a message through the screen reader
#   settings: object with get(key, default) and set(key, value)
#   translate(text): translation function, or identity
#   bib_path: where the running bibliography is saved
#
# Tab order: Category, Citation style, Source type, DOI or ISBN, Look up,
# the fields for that source, Generate citation, Fix title case, Clear
# fields, Add to bibliography, Bibliography, each result with its Copy
# button, then How to write it by hand.
#
# Access keys: C category, S style, T type, D DOI or ISBN, U look up,
# G generate, X fix title case, L clear, A add to bibliography,
# B bibliography, W how to write it by hand.

import threading

import wx

try:
	from . import citationEngine as engine
	from . import sourceLookup
	from .bibliography import Bibliography
except ImportError:  # running as a plain script folder
	import citationEngine as engine
	import sourceLookup
	from bibliography import Bibliography

FIELD_WIDTH = 560

# Settings and their defaults. Both hosts store these.
DEFAULTS = {
	"focusResult": True,
	"announceCategory": True,
	"lookupEnabled": True,
}


def copy_rich(plain: str, html_text: str) -> bool:
	"""Put HTML and plain text on the clipboard so Word keeps italics, bold, superscript, and indents."""
	data = wx.DataObjectComposite()
	data.Add(wx.HTMLDataObject(html_text), True)
	data.Add(wx.TextDataObject(plain))
	if not wx.TheClipboard.Open():
		return False
	try:
		wx.TheClipboard.SetData(data)
		wx.TheClipboard.Flush()
	finally:
		wx.TheClipboard.Close()
	return True


def formatting_words(out, _) -> list[str]:
	looks = []
	if out.words("italic"):
		looks.append(_("italics"))
	if out.words("bold"):
		looks.append(_("bold"))
	if out.words("sup"):
		looks.append(_("superscript"))
	return looks


class CitationPanel(wx.Panel):
	def __init__(self, parent, announce, settings, translate=None, bib_path=None):
		super().__init__(parent)
		self._ = translate or (lambda s: s)
		self.announce = announce
		self.settings = settings
		self.bibliography = Bibliography(bib_path)
		self._values: dict[str, str] = {}
		self.fieldCtrls: dict[str, wx.TextCtrl] = {}
		self.resultCtrls: list[wx.TextCtrl] = []
		self.result = None
		self._lookup_busy = False
		_ = self._

		sizer = wx.BoxSizer(wx.VERTICAL)

		def labeled(label, make, into=None, parent=None):
			# The label must be created before its control. Screen readers
			# take a control's name from the static text just before it.
			target = into or sizer
			target.Add(wx.StaticText(parent or self, label=label), flag=wx.TOP, border=6)
			ctrl = make()
			target.Add(ctrl, flag=wx.EXPAND)
			return ctrl

		# Category comes first and filters the style list.
		self.categoryLabel = wx.StaticText(self, label=_("&Category:"))
		sizer.Add(self.categoryLabel)
		self.categoryChoice = wx.Choice(self, choices=[_(label) for _k, label, _s in engine.CATEGORIES])
		sizer.Add(self.categoryChoice, flag=wx.EXPAND)
		self.styleChoice = labeled(_("Citation &style:"), lambda: wx.Choice(self))
		self.typeChoice = labeled(_("Source &type:"), lambda: wx.Choice(self, choices=[_(label) for _k, label in engine.SOURCE_TYPES]))

		cat = settings.get("category", "all")
		self.categoryChoice.SetSelection(self._index([(k, l) for k, l, _s in engine.CATEGORIES], cat))
		self._fill_styles(settings.get("style", "apa7"))
		self.typeChoice.SetSelection(self._index(engine.SOURCE_TYPES, settings.get("sourceType", "book")))

		self.categoryChoice.Bind(wx.EVT_CHOICE, self.onCategory)
		self.styleChoice.Bind(wx.EVT_CHOICE, self.onStyle)
		self.typeChoice.Bind(wx.EVT_CHOICE, self.onType)

		# DOI or ISBN lookup
		self.lookupCtrl = labeled(_("&DOI or ISBN to look up (optional, fills in the fields for you):"),
			lambda: wx.TextCtrl(self, style=wx.TE_PROCESS_ENTER, size=(FIELD_WIDTH, -1)))
		self.lookupCtrl.Bind(wx.EVT_TEXT_ENTER, self.onLookup)
		self.lookupButton = wx.Button(self, label=_("Look &up"))
		self.lookupButton.Bind(wx.EVT_BUTTON, self.onLookup)
		sizer.Add(self.lookupButton, flag=wx.TOP, border=2)

		self.fieldsPanel = wx.Panel(self)
		self.fieldsSizer = wx.BoxSizer(wx.VERTICAL)
		self.fieldsPanel.SetSizer(self.fieldsSizer)
		sizer.Add(self.fieldsPanel, flag=wx.EXPAND)

		row1 = wx.BoxSizer(wx.HORIZONTAL)
		self.generateButton = wx.Button(self, label=_("&Generate citation"))
		self.generateButton.Bind(wx.EVT_BUTTON, self.onGenerate)
		self.caseButton = wx.Button(self, label=_("Fi&x title case"))
		self.caseButton.Bind(wx.EVT_BUTTON, self.onFixCase)
		self.clearButton = wx.Button(self, label=_("C&lear fields"))
		self.clearButton.Bind(wx.EVT_BUTTON, self.onClear)
		for b in (self.generateButton, self.caseButton, self.clearButton):
			row1.Add(b, flag=wx.RIGHT, border=6)
		sizer.Add(row1, flag=wx.TOP, border=8)
		row2 = wx.BoxSizer(wx.HORIZONTAL)
		self.addBibButton = wx.Button(self, label=_("&Add to bibliography"))
		self.addBibButton.Bind(wx.EVT_BUTTON, self.onAddToBibliography)
		self.bibButton = wx.Button(self, label=self._bib_label())
		self.bibButton.Bind(wx.EVT_BUTTON, self.onOpenBibliography)
		row2.Add(self.addBibButton, flag=wx.RIGHT, border=6)
		row2.Add(self.bibButton)
		sizer.Add(row2, flag=wx.TOP, border=4)

		self.resultsPanel = wx.Panel(self)
		self.resultsSizer = wx.BoxSizer(wx.VERTICAL)
		self.resultsPanel.SetSizer(self.resultsSizer)
		sizer.Add(self.resultsPanel, flag=wx.EXPAND)

		self.explainCtrl = labeled(_("How to &write it by hand:"),
			lambda: wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(FIELD_WIDTH, 180)))
		self.explainCtrl.SetValue(_("Fill in the fields and choose Generate citation. A step by step explanation of each part will appear here."))

		self.SetSizer(sizer)
		self._apply_lookup_setting()
		self._build_fields()

	# ---------------------------------------------------------------- helpers

	@staticmethod
	def _index(options, key):
		for i, (k, _label) in enumerate(options):
			if k == key:
				return i
		return 0

	def setting(self, key):
		return self.settings.get(key, DEFAULTS.get(key))

	@property
	def category_key(self) -> str:
		return engine.CATEGORIES[self.categoryChoice.GetSelection()][0]

	@property
	def style_key(self) -> str:
		return self._style_keys[self.styleChoice.GetSelection()]

	@property
	def type_key(self) -> str:
		return engine.SOURCE_TYPES[self.typeChoice.GetSelection()][0]

	def _bib_label(self) -> str:
		return self._("&Bibliography ({n} sources)...").format(n=len(self.bibliography)) if len(self.bibliography) != 1 \
			else self._("&Bibliography (1 source)...")

	def _apply_lookup_setting(self):
		on = bool(self.setting("lookupEnabled"))
		self.lookupCtrl.Enable(on)
		self.lookupButton.Enable(on)

	def _fill_styles(self, keep: str):
		styles = engine.styles_in_category(self.category_key)
		self._style_keys = [k for k, _l in styles]
		self.styleChoice.Set([self._(label) for _k, label in styles])
		self.styleChoice.SetSelection(self._style_keys.index(keep) if keep in self._style_keys else 0)

	def _relayout(self):
		self.Layout()
		top = self.GetTopLevelParent()
		top.Layout()
		top.Fit()

	def _save_values(self):
		for key, ctrl in self.fieldCtrls.items():
			self._values[key] = ctrl.GetValue()

	def _build_fields(self, save: bool = True):
		_ = self._
		if save:
			self._save_values()
		self.fieldsPanel.Freeze()
		self.fieldsPanel.DestroyChildren()
		self.fieldsSizer.Clear()
		self.fieldCtrls = {}
		for spec in engine.FIELD_SPECS[self.type_key]:
			label = _(spec.label)
			if spec.required:
				label = _("{label}, required").format(label=label)
			if spec.hint:
				label = f"{label} ({_(spec.hint)})"
			text = wx.StaticText(self.fieldsPanel, label=label + ":")
			text.Wrap(FIELD_WIDTH)
			style = wx.TE_MULTILINE if spec.multiline else wx.TE_PROCESS_ENTER
			size = (FIELD_WIDTH, 70) if spec.multiline else (FIELD_WIDTH, -1)
			ctrl = wx.TextCtrl(self.fieldsPanel, style=style, size=size, value=self._values.get(spec.key, ""))
			if not spec.multiline:
				ctrl.Bind(wx.EVT_TEXT_ENTER, self.onGenerate)
			self.fieldsSizer.Add(text, flag=wx.TOP, border=6)
			self.fieldsSizer.Add(ctrl, flag=wx.EXPAND)
			self.fieldCtrls[spec.key] = ctrl
		self.fieldsPanel.Thaw()
		self.fieldsPanel.Layout()
		self._relayout()

	def _clear_results(self):
		self.resultsPanel.DestroyChildren()
		self.resultsSizer.Clear()
		self.resultCtrls = []
		self.result = None

	def _missing_required(self) -> list[str]:
		return [self._(s.label) for s in engine.FIELD_SPECS[self.type_key]
			if s.required and not self.fieldCtrls[s.key].GetValue().strip()]

	def load_source(self, source_type: str, values: dict[str, str]):
		"""Put a source into the form: used by lookup and by Load into form."""
		self.typeChoice.SetSelection(self._index(engine.SOURCE_TYPES, source_type))
		keep = {"cite_page": self._values.get("cite_page", "")}
		self._values = {**keep, **{k: v for k, v in values.items() if v}}
		self._build_fields(save=False)
		self._clear_results()
		self._relayout()

	# ----------------------------------------------------------------- events

	def onCategory(self, evt):
		self._fill_styles(self.style_key if self._style_keys else "")
		self._clear_results()
		self._relayout()
		if self.setting("announceCategory"):
			n = len(self._style_keys)
			names = ", ".join(self.styleChoice.GetString(i) for i in range(n))
			msg = self._("{n} styles: {names}") if n != 1 else self._("1 style: {names}")
			wx.CallLater(300, self.announce, msg.format(n=n, names=names))

	def onStyle(self, evt):
		self._clear_results()
		self._relayout()

	def onType(self, evt):
		self._build_fields()
		self._clear_results()
		self._relayout()

	def onClear(self, evt):
		self._values = {}
		for ctrl in self.fieldCtrls.values():
			ctrl.SetValue("")
		self.lookupCtrl.SetValue("")
		self._clear_results()
		self._relayout()
		first = next(iter(self.fieldCtrls.values()), None)
		if first:
			first.SetFocus()
		self.announce(self._("Fields cleared"))

	# Lookup -----------------------------------------------------------------

	def onLookup(self, evt=None):
		_ = self._
		if self._lookup_busy or not self.setting("lookupEnabled"):
			return
		query = self.lookupCtrl.GetValue().strip()
		if not query:
			self.lookupCtrl.SetFocus()
			self.announce(_("Type a DOI or an ISBN first."))
			return
		try:
			sourceLookup.classify(query)
		except sourceLookup.LookupError_ as e:
			self.lookupCtrl.SetFocus()
			wx.CallLater(150, self.announce, str(e))
			return
		self._lookup_busy = True
		self.lookupButton.Disable()
		self.announce(_("Looking up. This can take a few seconds."))

		def work():
			try:
				result = ("ok", sourceLookup.lookup(query))
			except sourceLookup.LookupError_ as e:
				result = ("error", str(e))
			except Exception:  # never let a lookup crash the screen reader
				result = ("error", "Something went wrong with the lookup. You can still fill in the fields yourself.")
			wx.CallAfter(self._lookup_done, result)

		threading.Thread(target=work, daemon=True).start()

	def _lookup_done(self, result):
		if not self:  # the window was closed while we waited
			return
		_ = self._
		self._lookup_busy = False
		self.lookupButton.Enable(bool(self.setting("lookupEnabled")))
		status, payload = result
		if status == "error":
			self.lookupCtrl.SetFocus()
			wx.CallLater(150, self.announce, payload)
			return
		source_type, values = payload
		self.load_source(source_type, values)
		type_label = _(dict(engine.SOURCE_TYPES)[source_type])
		missing = self._missing_required()
		msg = _("Found: {title}. Source type set to {kind}. Check every field before generating.").format(title=values.get("title", ""), kind=type_label)
		if missing:
			msg += " " + _("Still needed: {fields}.").format(fields=", ".join(missing))
			first = next(k for k, s in ((s.key, s) for s in engine.FIELD_SPECS[source_type]) if s.required and not self.fieldCtrls[k].GetValue().strip())
			self.fieldCtrls[first].SetFocus()
		else:
			next(iter(self.fieldCtrls.values())).SetFocus()
		wx.CallLater(200, self.announce, msg)

	# Title case -------------------------------------------------------------

	def onFixCase(self, evt):
		_ = self._
		changed = []
		for key in ("title", "container"):
			ctrl = self.fieldCtrls.get(key)
			if not ctrl or not ctrl.GetValue().strip():
				continue
			if key == "container" and self.type_key not in ("chapter",):
				continue  # only a chapter's book title is a title we should recase
			mode = engine.title_case_mode(self.style_key, self.type_key, key)
			new = engine.convert_case(ctrl.GetValue().strip(), mode)
			if new != ctrl.GetValue():
				ctrl.SetValue(new)
			changed.append((mode, new))
		if not changed:
			self.fieldCtrls.get("title", self.lookupCtrl).SetFocus()
			self.announce(_("Type a title first."))
			return
		mode, new = changed[0]
		case_name = _("sentence case") if mode == "sentence" else _("title case")
		self.announce(_("Title changed to {case}: {title}. Names of people, places, and organizations need capitals; check them.").format(case=case_name, title=new))

	# Generate ---------------------------------------------------------------

	def onGenerate(self, evt=None):
		self._save_values()
		try:
			result = engine.build(self.style_key, self.type_key, self._values)
		except engine.CitationError as e:
			ctrl = self.fieldCtrls.get(e.field_key)
			if ctrl:
				ctrl.SetFocus()
			wx.CallLater(150, self.announce, str(e))
			return
		self.result = result
		self.settings.set("category", self.category_key)
		self.settings.set("style", self.style_key)
		self.settings.set("sourceType", self.type_key)
		self._show_result(result)

	def _show_result(self, result):
		_ = self._
		self.resultsPanel.Freeze()
		self._clear_results()
		self.result = result
		for out in result.outputs:
			label = wx.StaticText(self.resultsPanel, label=_(out.label) + ":")
			box = wx.TextCtrl(self.resultsPanel, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(FIELD_WIDTH, 60))
			box.SetValue(out.plain())
			for start, end, part in out.format_ranges():
				attr = wx.TextAttr()
				if part.italic:
					attr.SetFontStyle(wx.FONTSTYLE_ITALIC)
				if part.bold:
					attr.SetFontWeight(wx.FONTWEIGHT_BOLD)
				box.SetStyle(start, end, attr)
			box.SetInsertionPoint(0)
			copy = wx.Button(self.resultsPanel, label=_("Copy {label}").format(label=_(out.label)))
			copy.Bind(wx.EVT_BUTTON, lambda e, o=out: self.copy(o))
			self.resultsSizer.Add(label, flag=wx.TOP, border=6)
			self.resultsSizer.Add(box, flag=wx.EXPAND)
			self.resultsSizer.Add(copy, flag=wx.TOP, border=2)
			self.resultCtrls.append(box)
		self.resultsPanel.Thaw()
		self.explainCtrl.SetValue(result.explain_all())
		self.explainCtrl.SetInsertionPoint(0)
		self.resultsPanel.Layout()
		self._relayout()
		if self.resultCtrls and self.setting("focusResult"):
			self.resultCtrls[0].SetFocus()
		elif self.resultCtrls:
			self.announce(_("Citation ready. {n} results below.").format(n=len(self.resultCtrls)))

	def copy(self, out):
		_ = self._
		if copy_rich(out.plain(), out.html()):
			looks = formatting_words(out, _)
			if looks:
				self.announce(_("Copied with {formatting}, ready to paste into Word").format(formatting=_(" and ").join(looks)))
			else:
				self.announce(_("Copied"))
		else:
			self.announce(_("Could not copy. Try again."))

	# Bibliography -----------------------------------------------------------

	def onAddToBibliography(self, evt):
		_ = self._
		self._save_values()
		try:
			res = engine.build(self.style_key, self.type_key, self._values)
		except engine.CitationError as e:
			ctrl = self.fieldCtrls.get(e.field_key)
			if ctrl:
				ctrl.SetFocus()
			wx.CallLater(150, self.announce, str(e))
			return
		self.bibliography.add(self.type_key, self._values)
		self.bibButton.SetLabel(self._bib_label())
		msg = _("Added. Your bibliography has {n} sources.").format(n=len(self.bibliography))
		if res.list_entry() is None:
			msg += " " + _("Note: this style does not list this kind of source in the bibliography. It will show if you switch styles.")
		self.announce(msg)

	def onOpenBibliography(self, evt):
		dlg = BibliographyDialog(self.GetTopLevelParent(), self)
		dlg.ShowModal()
		dlg.Destroy()
		self.bibButton.SetLabel(self._bib_label())
		self.bibButton.SetFocus()


class BibliographyDialog(wx.Dialog):
	"""Shows the saved sources in the current style. Escape closes it."""

	def __init__(self, parent, panel: CitationPanel):
		_ = panel._
		self.panel = panel
		self.bib = panel.bibliography
		self.style = panel.style_key
		super().__init__(parent, title=_("Bibliography"))
		sizer = wx.BoxSizer(wx.VERTICAL)

		self.summary = wx.StaticText(self, label="")
		sizer.Add(self.summary, flag=wx.ALL, border=8)
		sizer.Add(wx.StaticText(self, label=_("&Sources:")), flag=wx.LEFT | wx.RIGHT, border=8)
		self.listBox = wx.ListBox(self, size=(FIELD_WIDTH + 80, 260))
		self.listBox.Bind(wx.EVT_KEY_DOWN, self.onListKey)
		sizer.Add(self.listBox, flag=wx.EXPAND | wx.LEFT | wx.RIGHT, border=8)

		row = wx.BoxSizer(wx.HORIZONTAL)
		self.copyButton = wx.Button(self, label=_("Copy whole &page"))
		self.copyButton.Bind(wx.EVT_BUTTON, self.onCopy)
		self.loadButton = wx.Button(self, label=_("&Load into form"))
		self.loadButton.Bind(wx.EVT_BUTTON, self.onLoad)
		self.removeButton = wx.Button(self, label=_("&Remove"))
		self.removeButton.Bind(wx.EVT_BUTTON, self.onRemove)
		for b in (self.copyButton, self.loadButton, self.removeButton):
			row.Add(b, flag=wx.RIGHT, border=6)
		sizer.Add(row, flag=wx.ALL, border=8)
		row2 = wx.BoxSizer(wx.HORIZONTAL)
		self.upButton = wx.Button(self, label=_("Move &up"))
		self.upButton.Bind(wx.EVT_BUTTON, lambda e: self.onMove(-1))
		self.downButton = wx.Button(self, label=_("Move &down"))
		self.downButton.Bind(wx.EVT_BUTTON, lambda e: self.onMove(1))
		self.clearButton = wx.Button(self, label=_("Clear &all"))
		self.clearButton.Bind(wx.EVT_BUTTON, self.onClearAll)
		closeButton = wx.Button(self, wx.ID_CLOSE, label=_("Close"))
		closeButton.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
		for b in (self.upButton, self.downButton, self.clearButton, closeButton):
			row2.Add(b, flag=wx.RIGHT, border=6)
		sizer.Add(row2, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=8)
		self.SetEscapeId(wx.ID_CLOSE)
		self.SetSizerAndFit(sizer)
		self.refresh()
		self.CentreOnParent()
		self.listBox.SetFocus()

	@property
	def numbered(self) -> bool:
		return self.style in engine.NUMBERED_STYLES

	def refresh(self, select: int | None = 0):
		_ = self.panel._
		rows, skipped = self.bib.render(self.style)
		self.rows = rows
		self.listBox.Set([e.plain() for _i, e in rows])
		style_name = _(engine.STYLE_LABELS[self.style])
		heading = self.bib.heading(self.style)
		order = _("in the order you added them") if self.numbered else _("in alphabetical order")
		text = _("{n} sources in {style}, {order}, under the heading {heading}.").format(n=len(rows), style=style_name, order=order, heading=heading)
		if skipped:
			text += " " + _("{n} more are not listed because this style keeps them out of the bibliography.").format(n=len(skipped))
		self.summary.SetLabel(text)
		self.summary.Wrap(FIELD_WIDTH + 80)
		has = bool(rows)
		for b in (self.copyButton, self.loadButton, self.removeButton, self.clearButton):
			b.Enable(has or (b is self.clearButton and len(self.bib) > 0))
		self.upButton.Enable(has and self.numbered)
		self.downButton.Enable(has and self.numbered)
		if has and select is not None:
			self.listBox.SetSelection(max(0, min(select, len(rows) - 1)))
		self.Layout()

	def _selected_item(self) -> int | None:
		i = self.listBox.GetSelection()
		if i == wx.NOT_FOUND or i >= len(self.rows):
			return None
		return self.rows[i][0]

	def onListKey(self, evt):
		if evt.GetKeyCode() == wx.WXK_DELETE:
			self.onRemove(None)
		else:
			evt.Skip()

	def onCopy(self, evt):
		_ = self.panel._
		if copy_rich(self.bib.page_plain(self.style), self.bib.page_html(self.style)):
			self.panel.announce(_("Copied {n} sources with the heading and hanging indents. Paste into a new page in Word.").format(n=len(self.rows)))
		else:
			self.panel.announce(_("Could not copy. Try again."))

	def onLoad(self, evt):
		_ = self.panel._
		item_index = self._selected_item()
		if item_index is None:
			return
		item = self.bib.remove(item_index)
		self.panel.load_source(item["source_type"], item["values"])
		self.EndModal(wx.ID_OK)
		self.panel.announce(_("Loaded into the form and taken off the list. Choose Add to bibliography after you edit it."))

	def onRemove(self, evt):
		_ = self.panel._
		item_index = self._selected_item()
		if item_index is None:
			return
		pos = self.listBox.GetSelection()
		self.bib.remove(item_index)
		self.refresh(select=pos)
		self.panel.announce(_("Removed. {n} sources left.").format(n=len(self.rows)))
		self.listBox.SetFocus()

	def onMove(self, offset: int):
		_ = self.panel._
		item_index = self._selected_item()
		if item_index is None:
			return
		new = self.bib.move(item_index, offset)
		pos = next((p for p, (i, _e) in enumerate(self.bib.render(self.style)[0]) if i == new), 0)
		self.refresh(select=pos)
		self.listBox.SetFocus()
		self.panel.announce(_("Moved to number {n}.").format(n=pos + 1))

	def onClearAll(self, evt):
		_ = self.panel._
		answer = wx.MessageBox(_("Remove all {n} sources from your bibliography? This can't be undone.").format(n=len(self.bib)),
			_("Clear bibliography"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self)
		if answer == wx.YES:
			self.bib.clear()
			self.refresh()
			self.panel.announce(_("Bibliography cleared."))
		self.listBox.SetFocus()
