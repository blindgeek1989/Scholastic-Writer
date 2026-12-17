# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

"""Scholastic Writing standalone app.

Works with any Windows screen reader (NVDA, JAWS, Narrator). Uses the same
citation screen as the NVDA add-on, from core/.

Run from source:  python app/scholastic_writing.py
"""

import json
import os
import pathlib
import sys
import webbrowser

import wx

HERE = pathlib.Path(getattr(sys, "_MEIPASS", pathlib.Path(__file__).resolve().parent))
for candidate in (HERE / "core", HERE.parent / "core"):
	if candidate.is_dir():
		sys.path.insert(0, str(candidate))
		break

from citationPanel import DEFAULTS, CitationPanel  # noqa: E402

APP_NAME = "Scholastic Writing"
VERSION = "0.3.0"


def settings_path() -> pathlib.Path:
	base = os.environ.get("APPDATA") or os.path.join(pathlib.Path.home(), ".config")
	return pathlib.Path(base) / "ScholasticWriting" / "settings.json"


class JsonSettings:
	"""Remembers the last category, style, and source type between runs."""

	def __init__(self, path: pathlib.Path):
		self.path = path
		try:
			self.data = json.loads(path.read_text(encoding="utf-8"))
		except (OSError, ValueError):
			self.data = {}

	def get(self, key, default):
		return self.data.get(key, default)

	def set(self, key, value):
		self.data[key] = value
		try:
			self.path.parent.mkdir(parents=True, exist_ok=True)
			self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
		except OSError:
			pass  # settings are a convenience; never block the user


class Announcer:
	"""Speaks through the running screen reader when accessible_output2 is
	installed (NVDA, JAWS, Narrator). Always shows the message in the status
	bar too, so nothing is lost if speech is unavailable."""

	def __init__(self, frame):
		self.frame = frame
		self.output = None
		try:
			from accessible_output2.outputs.auto import Auto
			self.output = Auto()
		except Exception:
			self.output = None

	def __call__(self, text: str):
		self.frame.SetStatusText(text)
		if self.output is not None:
			try:
				self.output.output(text, interrupt=False)
			except Exception:
				pass


class MainFrame(wx.Frame):
	def __init__(self):
		super().__init__(None, title=APP_NAME)
		self.CreateStatusBar()
		self.announce = Announcer(self)

		menubar = wx.MenuBar()
		fileMenu = wx.Menu()
		optionsItem = fileMenu.Append(wx.ID_PREFERENCES, "&Options...")
		exitItem = fileMenu.Append(wx.ID_EXIT, "E&xit\tAlt+F4")
		menubar.Append(fileMenu, "&File")
		helpMenu = wx.Menu()
		helpItem = helpMenu.Append(wx.ID_HELP, "&How to use Scholastic Writing\tF1")
		aboutItem = helpMenu.Append(wx.ID_ABOUT, "&About")
		menubar.Append(helpMenu, "&Help")
		self.SetMenuBar(menubar)
		self.Bind(wx.EVT_MENU, lambda e: self.Close(), exitItem)
		self.Bind(wx.EVT_MENU, self.onOptions, optionsItem)
		self.Bind(wx.EVT_MENU, self.onHelp, helpItem)
		self.Bind(wx.EVT_MENU, self.onAbout, aboutItem)
		self.SetAcceleratorTable(wx.AcceleratorTable([(wx.ACCEL_NORMAL, wx.WXK_F1, wx.ID_HELP)]))

		outer = wx.Panel(self)
		sizer = wx.BoxSizer(wx.VERTICAL)
		self.settings = JsonSettings(settings_path())
		self.panel = CitationPanel(outer, announce=self.announce, settings=self.settings,
			bib_path=settings_path().parent / "bibliography.json")
		sizer.Add(self.panel, flag=wx.ALL | wx.EXPAND, border=10)
		outer.SetSizer(sizer)

		self.Fit()
		self.CentreOnScreen()
		# Focus Category after the window is shown, so it lands on the
		# control and not on the container.
		wx.CallAfter(self.panel.categoryChoice.SetFocus)

	def onHelp(self, evt):
		page = HERE / "help.html"
		if page.exists():
			webbrowser.open(page.as_uri())
		else:
			self.announce("The help page is missing.")

	def onOptions(self, evt):
		dlg = OptionsDialog(self, self.settings)
		if dlg.ShowModal() == wx.ID_OK:
			dlg.save()
			self.panel._apply_lookup_setting()
			self.announce("Options saved.")
		dlg.Destroy()

	def onAbout(self, evt):
		wx.MessageBox(
			f"{APP_NAME} {VERSION}\n\nBuilds citations in twelve styles, keeps a running bibliography, and explains how to write each citation by hand.\n\nBy Aaron Linson.",
			f"About {APP_NAME}", wx.OK | wx.ICON_INFORMATION, self)


class OptionsDialog(wx.Dialog):
	"""The same three options the NVDA add-on has in NVDA's Settings."""

	def __init__(self, parent, settings):
		super().__init__(parent, title="Options")
		self.settings = settings
		sizer = wx.BoxSizer(wx.VERTICAL)
		self.focusResult = wx.CheckBox(self, label="Move &focus to the first result after generating a citation")
		self.announceCategory = wx.CheckBox(self, label="&Speak the list of styles when the category changes")
		self.lookupEnabled = wx.CheckBox(self, label="Allow DOI and ISBN &lookups over the internet (Crossref and Open Library)")
		for key, box in (("focusResult", self.focusResult), ("announceCategory", self.announceCategory), ("lookupEnabled", self.lookupEnabled)):
			box.SetValue(bool(settings.get(key, DEFAULTS[key])))
			sizer.Add(box, flag=wx.ALL, border=8)
		sizer.Add(self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL), flag=wx.ALL | wx.ALIGN_RIGHT, border=8)
		self.SetSizerAndFit(sizer)
		self.CentreOnParent()
		self.focusResult.SetFocus()

	def save(self):
		self.settings.set("focusResult", self.focusResult.GetValue())
		self.settings.set("announceCategory", self.announceCategory.GetValue())
		self.settings.set("lookupEnabled", self.lookupEnabled.GetValue())


def main():
	app = wx.App()
	frame = MainFrame()
	frame.Show()
	app.MainLoop()


if __name__ == "__main__":
	main()
