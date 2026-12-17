"""Keyboard and screen tests for the shared panel, the standalone app, and the
NVDA dialog. Runs the real wx controls. Needs a display (on Linux CI, run
under xvfb-run). Skipped when wx is not installed.

NVDA itself is replaced with small stand-in modules so the add-on code can be
loaded and driven. Live testing with NVDA and JAWS is in TESTING.md.
"""

import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "app"))

try:
	import wx
except ImportError:  # pragma: no cover
	wx = None

SPOKEN: list[str] = []


def focusable_order(win):
	"""Controls a Tab key would visit, in order, with the label a screen reader would read."""
	out = []
	last_label = None
	for child in win.GetChildren():
		if isinstance(child, wx.StaticText):
			last_label = child.GetLabel().replace("&", "")
			continue
		if isinstance(child, wx.Panel):
			out.extend(focusable_order(child))
			continue
		if child.IsShown() and child.IsEnabled() and child.AcceptsFocus():
			name = child.GetLabel().replace("&", "") if isinstance(child, wx.Button) else last_label
			out.append((child, name))
			last_label = None
	return out


@unittest.skipIf(wx is None, "wxPython not installed")
class PanelTests(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.app = wx.App()

	def setUp(self):
		import scholastic_writing as appmod
		SPOKEN.clear()
		appmod.settings_path = lambda: pathlib.Path("/tmp/claude-sw-test/settings.json")
		self.frame = appmod.MainFrame()
		self.frame.announce = SPOKEN.append
		self.panel = self.frame.panel
		self.panel.announce = SPOKEN.append
		self.frame.Show()
		self.pump(100)  # let the startup focus move finish, as it would for a real user

	def tearDown(self):
		self.frame.Destroy()
		wx.Yield()

	def pump(self, ms=400):
		wx.MilliSleep(ms)
		for _ in range(5):
			wx.Yield()

	def select(self, choice, index, handler):
		choice.SetSelection(index)
		handler(None)

	def test_app_opens_with_focus_on_category(self):
		self.pump(100)
		self.assertIs(wx.Window.FindFocus(), self.panel.categoryChoice)

	def test_tab_order_starts_with_category_then_style_then_type(self):
		order = focusable_order(self.panel)
		names = [n for _c, n in order]
		self.assertEqual(names[:3], ["Category:", "Citation style:", "Source type:"])
		self.assertTrue(names[3].startswith("Authors, required"))
		self.assertIn("Generate citation", names)
		self.assertEqual(names[-1], "How to write it by hand:")

	def test_every_focusable_control_has_a_name(self):
		for ctrl, name in focusable_order(self.panel):
			self.assertTrue(name, f"{ctrl.__class__.__name__} has no label")

	def test_access_keys_are_unique(self):
		labels = [self.panel.categoryLabel.GetLabel(), "Citation &style:", "Source &type:",
			self.panel.generateButton.GetLabel(), self.panel.clearButton.GetLabel(), "How to &write it by hand:"]
		keys = [l[l.index("&") + 1].lower() for l in labels]
		self.assertEqual(len(keys), len(set(keys)), keys)

	def test_category_filters_styles_and_announces(self):
		cats = [k for k, _l, _s in __import__("citationEngine").CATEGORIES]
		self.select(self.panel.categoryChoice, cats.index("engineering"), self.panel.onCategory)
		self.assertEqual(self.panel.styleChoice.GetCount(), 1)
		self.assertEqual(self.panel.style_key, "ieee")
		self.pump()
		self.assertTrue(any(m.startswith("1 style: IEEE") for m in SPOKEN), SPOKEN)

	def test_missing_field_moves_focus_and_speaks(self):
		self.panel.onGenerate()
		self.pump()
		self.assertIs(wx.Window.FindFocus(), self.panel.fieldCtrls["authors"])
		self.assertIn("Authors is required.", SPOKEN)

	def test_generate_shows_results_and_focuses_first(self):
		cats = [k for k, _l, _s in __import__("citationEngine").CATEGORIES]
		self.select(self.panel.categoryChoice, cats.index("science"), self.panel.onCategory)
		self.select(self.panel.typeChoice, 1, self.panel.onType)  # journal
		values = {"authors": "Ortiz, Maria", "date": "2019", "title": "Screen readers", "container": "J. Chem. Educ.",
			"volume": "96", "issue": "4", "pages": "1-9", "doi": "10.1021/x"}
		for k, v in values.items():
			self.panel.fieldCtrls[k].SetValue(v)
		self.panel.onGenerate()
		self.pump()
		self.assertEqual(len(self.panel.resultCtrls), 2)
		self.assertIs(wx.Window.FindFocus(), self.panel.resultCtrls[0])
		self.assertIn("2019", self.panel.resultCtrls[0].GetValue())
		self.assertIn("in bold", self.panel.explainCtrl.GetValue())
		buttons = [n for _c, n in focusable_order(self.panel) if n and n.startswith("Copy ")]
		self.assertEqual(len(buttons), 2)

	def test_values_survive_switching_source_type(self):
		self.panel.fieldCtrls["authors"].SetValue("Smith, Jane")
		self.select(self.panel.typeChoice, 2, self.panel.onType)
		self.select(self.panel.typeChoice, 0, self.panel.onType)
		self.assertEqual(self.panel.fieldCtrls["authors"].GetValue(), "Smith, Jane")


def install_fake_nvda():
	"""Minimal stand-ins for the NVDA modules the add-on imports."""
	import builtins
	builtins._ = lambda s: s
	conf = {}

	class Conf(dict):
		spec = {}

		def __getitem__(self, k):
			return conf.setdefault(k, {"category": "all", "style": "apa7", "sourceType": "book"})

	mods = {
		"addonHandler": types.SimpleNamespace(initTranslation=lambda: None),
		"config": types.SimpleNamespace(conf=Conf()),
		"ui": types.SimpleNamespace(message=SPOKEN.append),
		"gui": types.SimpleNamespace(),
		"globalPluginHandler": types.SimpleNamespace(GlobalPlugin=type("GlobalPlugin", (), {"__init__": lambda self: None, "terminate": lambda self: None})),
		"globalVars": types.SimpleNamespace(appArgs=types.SimpleNamespace(secure=False)),
		"scriptHandler": types.SimpleNamespace(script=lambda **kw: (lambda f: f)),
	}
	for name, mod in mods.items():
		sys.modules[name] = mod
	return conf


@unittest.skipIf(wx is None, "wxPython not installed")
class NvdaDialogTests(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.app = wx.App.Get() or wx.App()
		cls.conf = install_fake_nvda()
		# Stage the add-on package the way build.py does.
		import build
		cls.stage = build.stage_addon(pathlib.Path("/tmp/claude-sw-test/stage"))
		sys.path.insert(0, str(cls.stage / "globalPlugins"))

	def test_dialog_opens_on_category_and_escape_closes(self):
		from scholasticWriting.dialog import CitationDialog
		closed = []
		dlg = CitationDialog(None, on_close=lambda: closed.append(True))
		dlg.Show()
		for _ in range(5):
			wx.Yield()
		self.assertIs(wx.Window.FindFocus(), dlg.panel.categoryChoice)
		self.assertEqual(dlg.GetEscapeId(), wx.ID_CLOSE)
		dlg.panel.fieldCtrls["authors"].SetValue("Smith, Jane")
		dlg.panel.fieldCtrls["date"].SetValue("2020")
		dlg.panel.fieldCtrls["title"].SetValue("A book")
		dlg.panel.fieldCtrls["publisher"].SetValue("Press")
		dlg.panel.onGenerate()
		self.assertEqual(self.conf["scholasticWriting"]["style"], "apa7")
		dlg.Close()
		wx.Yield()
		self.assertEqual(closed, [True])


if __name__ == "__main__":
	unittest.main()
