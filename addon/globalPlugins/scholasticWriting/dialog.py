# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

# Scholastic Writing dialog for NVDA. All controls live in the shared
# CitationPanel (copied in from core/ by build.py), so the add-on and the
# standalone app stay identical.

import wx

import addonHandler
import config
import ui

from .citationPanel import CitationPanel

addonHandler.initTranslation()

CONF_SECTION = "scholasticWriting"


class NvdaSettings:
	"""Stores the last category, style, and source type in NVDA's config."""

	def get(self, key, default):
		try:
			return config.conf[CONF_SECTION][key]
		except KeyError:
			return default

	def set(self, key, value):
		config.conf[CONF_SECTION][key] = value


class CitationDialog(wx.Dialog):
	def __init__(self, parent, on_close=None):
		# Translators: title of the Scholastic Writing dialog.
		super().__init__(parent, title=_("Scholastic Writing citation builder"))
		self._on_close = on_close

		main = wx.BoxSizer(wx.VERTICAL)
		self.panel = CitationPanel(self, announce=ui.message, settings=NvdaSettings(), translate=_)
		main.Add(self.panel, flag=wx.ALL | wx.EXPAND, border=10)

		closeButton = wx.Button(self, wx.ID_CLOSE, label=_("Close"))  # Escape closes; Alt+C belongs to Category
		closeButton.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		main.Add(closeButton, flag=wx.ALL, border=10)
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.onCloseWindow)

		self.SetSizer(main)
		self.Fit()
		self.CentreOnScreen()
		# Focus Category after the window is shown, so it lands on the
		# control and not on the container.
		wx.CallAfter(self.focusFirst)

	def focusFirst(self):
		self.panel.categoryChoice.SetFocus()

	def onCloseWindow(self, evt):
		if self._on_close:
			self._on_close()
		self.Destroy()
