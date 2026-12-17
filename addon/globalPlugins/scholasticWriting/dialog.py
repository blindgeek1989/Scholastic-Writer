# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

# Scholastic Writing dialog and settings panel for NVDA. All citation
# controls live in the shared CitationPanel (copied in from core/ by
# build.py), so the add-on and the standalone app stay identical.

import os

import wx

import addonHandler
import config
import globalVars
import ui
from gui import guiHelper
from gui.settingsDialogs import SettingsPanel

from .citationPanel import CitationPanel

addonHandler.initTranslation()

CONF_SECTION = "scholasticWriting"


def bibliography_path() -> str:
	return os.path.join(globalVars.appArgs.configPath, "scholasticWriting", "bibliography.json")


class NvdaSettings:
	"""Stores the add-on's choices and options in NVDA's config."""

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
		self.panel = CitationPanel(self, announce=ui.message, settings=NvdaSettings(), translate=_, bib_path=bibliography_path())
		main.Add(self.panel, flag=wx.ALL | wx.EXPAND, border=10)

		# Escape closes the dialog. Close has no access key because Alt+C goes to Category.
		closeButton = wx.Button(self, wx.ID_CLOSE, label=_("Close"))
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


class ScholasticWritingSettingsPanel(SettingsPanel):
	# Translators: title of the add-on's page in NVDA's Settings dialog.
	title = _("Scholastic Writing")

	def makeSettings(self, settingsSizer):
		helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
		conf = config.conf[CONF_SECTION]
		# Translators: option in the Scholastic Writing settings.
		self.focusResult = helper.addItem(wx.CheckBox(self, label=_("Move &focus to the first result after generating a citation")))
		self.focusResult.SetValue(conf["focusResult"])
		# Translators: option in the Scholastic Writing settings.
		self.announceCategory = helper.addItem(wx.CheckBox(self, label=_("&Speak the list of styles when the category changes")))
		self.announceCategory.SetValue(conf["announceCategory"])
		# Translators: option in the Scholastic Writing settings.
		self.lookupEnabled = helper.addItem(wx.CheckBox(self, label=_("Allow DOI and ISBN &lookups over the internet (Crossref and Open Library)")))
		self.lookupEnabled.SetValue(conf["lookupEnabled"])

	def onSave(self):
		conf = config.conf[CONF_SECTION]
		conf["focusResult"] = self.focusResult.GetValue()
		conf["announceCategory"] = self.announceCategory.GetValue()
		conf["lookupEnabled"] = self.lookupEnabled.GetValue()
