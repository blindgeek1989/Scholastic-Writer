# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

# Scholastic Writing shared screen, used by both the NVDA add-on and the
# standalone app. Only wx is imported here. The host passes in:
#   announce(text): speaks a message through the screen reader
#   settings: object with get(key, default) and set(key, value)
#   translate(text): translation function, or identity
#
# Tab order: Category, Citation style, Source type, the fields for that
# source, Generate citation, Clear fields, each result with its Copy
# button, then How to write it by hand.

import wx

try:
	from . import citationEngine as engine
except ImportError:  # running as a plain script folder
	import citationEngine as engine

FIELD_WIDTH = 560


def copy_rich(plain: str, html_text: str) -> bool:
	"""Put HTML and plain text on the clipboard so Word keeps italics, bold, and superscript."""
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


class CitationPanel(wx.Panel):
	def __init__(self, parent, announce, settings, translate=None):
		super().__init__(parent)
		self._ = translate or (lambda s: s)
		self.announce = announce
		self.settings = settings
		self._values: dict[str, str] = {}
		self.fieldCtrls: dict[str, wx.TextCtrl] = {}
		self.resultCtrls: list[wx.TextCtrl] = []
		self.result = None
		_ = self._

		sizer = wx.BoxSizer(wx.VERTICAL)

		def labeled(label, make):
			# The label must be created before its control. Screen readers
			# take a control's name from the static text just before it.
			sizer.Add(wx.StaticText(self, label=label), flag=wx.TOP, border=6)
			ctrl = make()
			sizer.Add(ctrl, flag=wx.EXPAND)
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

		self.fieldsPanel = wx.Panel(self)
		self.fieldsSizer = wx.BoxSizer(wx.VERTICAL)
		self.fieldsPanel.SetSizer(self.fieldsSizer)
		sizer.Add(self.fieldsPanel, flag=wx.EXPAND)

		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.generateButton = wx.Button(self, label=_("&Generate citation"))
		self.generateButton.Bind(wx.EVT_BUTTON, self.onGenerate)
		self.clearButton = wx.Button(self, label=_("C&lear fields"))
		self.clearButton.Bind(wx.EVT_BUTTON, self.onClear)
		buttons.Add(self.generateButton)
		buttons.Add(self.clearButton, flag=wx.LEFT, border=6)
		sizer.Add(buttons, flag=wx.TOP, border=8)

		self.resultsPanel = wx.Panel(self)
		self.resultsSizer = wx.BoxSizer(wx.VERTICAL)
		self.resultsPanel.SetSizer(self.resultsSizer)
		sizer.Add(self.resultsPanel, flag=wx.EXPAND)

		self.explainCtrl = labeled(_("How to &write it by hand:"),
			lambda: wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(FIELD_WIDTH, 180)))
		self.explainCtrl.SetValue(_("Fill in the fields and choose Generate citation. A step by step explanation of each part will appear here."))

		self.SetSizer(sizer)
		self._build_fields()

	# ---------------------------------------------------------------- helpers

	@staticmethod
	def _index(options, key):
		for i, (k, _label) in enumerate(options):
			if k == key:
				return i
		return 0

	@property
	def category_key(self) -> str:
		return engine.CATEGORIES[self.categoryChoice.GetSelection()][0]

	@property
	def style_key(self) -> str:
		return self._style_keys[self.styleChoice.GetSelection()]

	@property
	def type_key(self) -> str:
		return engine.SOURCE_TYPES[self.typeChoice.GetSelection()][0]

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

	def _build_fields(self):
		_ = self._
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

	# ----------------------------------------------------------------- events

	def onCategory(self, evt):
		self._fill_styles(self.style_key if self._style_keys else "")
		self._clear_results()
		self._relayout()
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
		self._clear_results()
		self._relayout()
		first = next(iter(self.fieldCtrls.values()), None)
		if first:
			first.SetFocus()
		self.announce(self._("Fields cleared"))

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
		if self.resultCtrls:
			self.resultCtrls[0].SetFocus()

	def copy(self, out):
		_ = self._
		if copy_rich(out.plain(), out.html()):
			looks = []
			if out.words("italic"):
				looks.append(_("italics"))
			if out.words("bold"):
				looks.append(_("bold"))
			if out.words("sup"):
				looks.append(_("superscript"))
			if looks:
				self.announce(_("Copied with {formatting}, ready to paste into Word").format(formatting=_(" and ").join(looks)))
			else:
				self.announce(_("Copied"))
		else:
			self.announce(_("Could not copy. Try again."))
