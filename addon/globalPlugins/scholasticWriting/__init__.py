# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

# Scholastic Writing: builds citations in twelve styles from simple fields,
# explains how to write each one by hand, keeps a running bibliography, and
# copies everything with its formatting for Word.

import wx

import addonHandler
import config
import globalPluginHandler
import globalVars
import gui
from scriptHandler import script

addonHandler.initTranslation()

config.conf.spec["scholasticWriting"] = {
	"category": "string(default=all)",
	"style": "string(default=apa7)",
	"sourceType": "string(default=book)",
	"focusResult": "boolean(default=True)",
	"announceCategory": "boolean(default=True)",
	"lookupEnabled": "boolean(default=True)",
}


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	# Translators: category for this add-on's commands in the Input Gestures dialog.
	scriptCategory = _("Scholastic Writing")

	def __init__(self):
		super().__init__()
		self._dialog = None
		self._menuItem = None
		self._settingsPanel = None
		if globalVars.appArgs.secure:
			return
		from gui.settingsDialogs import NVDASettingsDialog
		from .dialog import ScholasticWritingSettingsPanel
		self._settingsPanel = ScholasticWritingSettingsPanel
		NVDASettingsDialog.categoryClasses.append(ScholasticWritingSettingsPanel)
		toolsMenu = gui.mainFrame.sysTrayIcon.toolsMenu
		# Translators: item in the NVDA Tools menu.
		self._menuItem = toolsMenu.Append(wx.ID_ANY, _("&Scholastic Writing citation builder..."))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self._onMenu, self._menuItem)

	def terminate(self):
		if self._settingsPanel is not None:
			from gui.settingsDialogs import NVDASettingsDialog
			try:
				NVDASettingsDialog.categoryClasses.remove(self._settingsPanel)
			except ValueError:
				pass
		if self._menuItem is not None:
			try:
				gui.mainFrame.sysTrayIcon.toolsMenu.Remove(self._menuItem)
			except (RuntimeError, AttributeError):
				pass
		if self._dialog:
			try:
				self._dialog.Destroy()
			except RuntimeError:
				pass
		super().terminate()

	def _onMenu(self, evt):
		wx.CallAfter(self._open)

	@script(
		# Translators: description of the command in the Input Gestures dialog.
		description=_("Opens the Scholastic Writing citation builder"),
		gesture="kb:NVDA+alt+w",
	)
	def script_openCitationBuilder(self, gesture):
		if globalVars.appArgs.secure:
			return
		wx.CallAfter(self._open)

	def _open(self):
		from .dialog import CitationDialog

		if self._dialog:
			self._dialog.Raise()
			self._dialog.focusFirst()
			return
		gui.mainFrame.prePopup()
		self._dialog = CitationDialog(gui.mainFrame, on_close=self._onDialogClosed)
		self._dialog.Show()
		gui.mainFrame.postPopup()

	def _onDialogClosed(self):
		self._dialog = None
