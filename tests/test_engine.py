"""Unit tests for the citation engine. Run with: python -m unittest discover tests"""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))

import citationEngine as c  # noqa: E402

BOOK = {
	"authors": "Smith, Jane Ann\nLee, Kwan",
	"date": "2020",
	"title": "Learning to listen: Sound and space",
	"edition": "2",
	"publisher": "Oxford University Press",
	"cite_page": "45-47",
}
JOURNAL = {
	"authors": "Ortiz, Maria\nChen, Li\nBrown, Sam",
	"date": "2019",
	"title": "Screen readers in the classroom",
	"container": "Journal of Visual Impairment and Blindness",
	"volume": "113",
	"issue": "4",
	"pages": "301-315",
	"doi": "doi:10.1177/0145482X19860000",
	"cite_page": "305",
}
WEB = {
	"date": "2021-03-15",
	"title": "Braille literacy today",
	"container": "American Foundation for the Blind",
	"url": "https://www.afb.org/braille",
	"accessed": "2026-12-16",
}


def plain(style, kind, values):
	return {o.key: o.plain() for o in c.build(style, kind, values).outputs}


class ApaTests(unittest.TestCase):
	def test_book(self):
		out = plain("apa7", "book", BOOK)
		self.assertEqual(out["apa_reference"],
			"Smith, J. A., & Lee, K. (2020). Learning to listen: Sound and space (2nd ed.). Oxford University Press.")
		self.assertEqual(out["apa_parenthetical"], "(Smith & Lee, 2020, pp. 45\u201347)")
		self.assertEqual(out["apa_narrative"], "Smith and Lee (2020)")

	def test_journal_italic_volume_and_doi(self):
		r = c.build("apa7", "journal", JOURNAL).outputs[0]
		self.assertIn("<i>113</i>(4)", r.html())
		self.assertTrue(r.plain().endswith("https://doi.org/10.1177/0145482X19860000"))
		self.assertEqual(plain("apa7", "journal", JOURNAL)["apa_parenthetical"], "(Ortiz et al., 2019, p. 305)")

	def test_web_no_author_title_moves_first(self):
		self.assertTrue(plain("apa7", "website", WEB)["apa_reference"].startswith("Braille literacy today. (2021, March 15)."))

	def test_no_date(self):
		v = dict(WEB, authors="Jones, Pat", date="")
		self.assertIn("(n.d.)", plain("apa7", "website", v)["apa_reference"])

	def test_hyphenated_initials(self):
		self.assertEqual(c.Name("Sartre", "Jean-Paul").initials(), "J.-P.")


class MlaTests(unittest.TestCase):
	def test_book(self):
		self.assertEqual(plain("mla9", "book", BOOK)["mla_works_cited"],
			"Smith, Jane Ann, and Kwan Lee. Learning to listen: Sound and space. 2nd ed., Oxford University Press, 2020.")

	def test_journal_et_al(self):
		out = plain("mla9", "journal", JOURNAL)
		self.assertTrue(out["mla_works_cited"].startswith("Ortiz, Maria, et al. \u201cScreen readers in the classroom.\u201d"))
		self.assertIn("vol. 113, no. 4, 2019, pp. 301-315", out["mla_works_cited"])
		self.assertEqual(out["mla_in_text"], "(Ortiz et al. 305)")

	def test_web_strips_scheme_and_accessed(self):
		out = plain("mla9", "website", WEB)["mla_works_cited"]
		self.assertIn("15 Mar. 2021, www.afb.org/braille.", out)
		self.assertTrue(out.endswith("Accessed 16 Dec. 2026."))


class ChicagoTests(unittest.TestCase):
	def test_book_notes(self):
		out = plain("chicago18", "book", BOOK)
		self.assertEqual(out["chicago_note"],
			"Jane Ann Smith and Kwan Lee, Learning to listen: Sound and space, 2nd ed. (Oxford University Press, 2020), 45\u201347.")
		self.assertEqual(out["chicago_short_note"], "Smith and Lee, Learning to listen, 45\u201347.")

	def test_journal_bibliography(self):
		out = plain("chicago18", "journal", JOURNAL)
		self.assertEqual(out["chicago_bibliography"],
			"Ortiz, Maria, Li Chen, and Sam Brown. \u201cScreen readers in the classroom.\u201d Journal of Visual Impairment and Blindness 113, no. 4 (2019): 301\u2013315. https://doi.org/10.1177/0145482X19860000.")
		# Chicago 18: three or more authors in notes become first author et al.
		self.assertEqual(out["chicago_short_note"], "Ortiz et al., \u201cScreen readers,\u201d 305.")
		self.assertTrue(out["chicago_note"].startswith("Maria Ortiz et al., "))

	def test_seven_authors_et_al(self):
		names = "\n".join(f"Last{i}, First{i}" for i in range(7))
		out = plain("chicago18", "book", dict(BOOK, authors=names))
		self.assertTrue(out["chicago_bibliography"].startswith("Last0, First0, First1 Last1, First2 Last2, et al."))


class TurabianTests(unittest.TestCase):
	def test_place_and_three_authors_in_notes(self):
		out = plain("turabian9", "book", dict(BOOK, place="New York"))
		self.assertIn("New York: Oxford University Press, 2020.", out["chicago_bibliography"])
		self.assertIn("(New York: Oxford University Press, 2020)", out["chicago_note"])
		jout = plain("turabian9", "journal", JOURNAL)
		self.assertTrue(jout["chicago_note"].startswith("Maria Ortiz, Li Chen, and Sam Brown, "))


class NewStyleTests(unittest.TestCase):
	def test_asa(self):
		out = plain("asa7", "journal", JOURNAL)
		self.assertEqual(out["asa_reference"],
			"Ortiz, Maria, Li Chen, and Sam Brown. 2019. \u201cScreen readers in the classroom.\u201d Journal of Visual Impairment and Blindness 113(4):301-315. doi:10.1177/0145482X19860000.")
		self.assertEqual(out["asa_in_text"], "(Ortiz, Chen, and Brown 2019:305)")

	def test_harvard(self):
		out = plain("harvard", "journal", JOURNAL)
		self.assertEqual(out["harvard_reference"],
			"Ortiz, M., Chen, L. and Brown, S. (2019) \u2018Screen readers in the classroom\u2019, Journal of Visual Impairment and Blindness, 113(4), pp. 301\u2013315. Available at: https://doi.org/10.1177/0145482X19860000")
		self.assertEqual(plain("harvard", "website", WEB)["harvard_reference"],
			"American Foundation for the Blind (2021) Braille literacy today. Available at: https://www.afb.org/braille (Accessed: 16 December 2026).")

	def test_ama(self):
		out = plain("ama11", "journal", JOURNAL)
		self.assertEqual(out["ama_reference"],
			"1. Ortiz M, Chen L, Brown S. Screen readers in the classroom. Journal of Visual Impairment and Blindness. 2019;113(4):301-315. doi:10.1177/0145482X19860000")
		r = c.build("ama11", "journal", JOURNAL).outputs[1]
		self.assertEqual(r.html(), "<sup>1</sup>")

	def test_ama_seven_authors(self):
		names = "\n".join(f"Last{i}, F" for i in range(7))
		self.assertIn("Last0 F, Last1 F, Last2 F, et al.", plain("ama11", "book", dict(BOOK, authors=names))["ama_reference"])

	def test_ieee(self):
		out = plain("ieee", "journal", dict(JOURNAL, date="2019-04"))
		self.assertEqual(out["ieee_reference"],
			"[1] M. Ortiz, L. Chen, and S. Brown, \u201cScreen readers in the classroom,\u201d Journal of Visual Impairment and Blindness, vol. 113, no. 4, pp. 301\u2013315, Apr. 2019, doi: 10.1177/0145482X19860000.")
		self.assertIn("New York: Oxford University Press, 2020.", plain("ieee", "book", dict(BOOK, place="New York"))["ieee_reference"])

	def test_acs_bold_year(self):
		r = c.build("acs", "journal", JOURNAL).outputs[0]
		self.assertIn("<b>2019</b>, <i>113</i> (4), 301\u2013315. DOI: 10.1177/0145482X19860000.", r.html())
		self.assertIn("in bold", r.explain())

	def test_cse(self):
		out = plain("cse9", "website", dict(WEB, authors="Jones, Pat"))
		self.assertEqual(out["cse_reference"],
			"1. Jones P. Braille literacy today. American Foundation for the Blind; 2021 Mar 15 [accessed 2026 Dec 16]. https://www.afb.org/braille")


class CategoryTests(unittest.TestCase):
	def test_every_style_is_in_a_real_category(self):
		listed = {s for k, _l, styles in c.CATEGORIES if k != "all" for s in styles}
		self.assertEqual(listed, {k for k, _ in c.STYLES})

	def test_all_category_has_every_style(self):
		self.assertEqual(len(c.styles_in_category("all")), len(c.STYLES))


class ValidationTests(unittest.TestCase):
	def test_missing_required_names_field(self):
		with self.assertRaises(c.CitationError) as ctx:
			c.build("apa7", "book", dict(BOOK, publisher=""))
		self.assertEqual(ctx.exception.field_key, "publisher")

	def test_bad_date(self):
		with self.assertRaises(c.CitationError) as ctx:
			c.build("apa7", "book", dict(BOOK, date="last spring"))
		self.assertEqual(ctx.exception.field_key, "date")

	def test_bad_month(self):
		with self.assertRaises(c.CitationError):
			c.build("mla9", "website", dict(WEB, date="2021-13-01"))


class ExplanationTests(unittest.TestCase):
	"""The hand-writing explanation is the teaching half of the add-on."""

	def test_every_output_explains_italics(self):
		for style, _ in c.STYLES:
			for kind, values in (("book", BOOK), ("journal", JOURNAL), ("website", WEB)):
				for o in c.build(style, kind, values).outputs:
					text = o.explain()
					self.assertIn("piece by piece", text)
					self.assertTrue("Italic text in this citation" in text or "Nothing in this citation is italic" in text)

	def test_no_em_dashes_anywhere(self):
		for style, _ in c.STYLES:
			for kind, values in (("book", BOOK), ("journal", JOURNAL), ("website", WEB)):
				r = c.build(style, kind, values)
				self.assertNotIn("\u2014", r.explain_all())
				for o in r.outputs:
					self.assertNotIn("\u2014", o.plain())


class KeyboardFlowTests(unittest.TestCase):
	"""Checks the data the dialog builds its tab order from.
	Live keyboard testing with NVDA on Windows is listed in TESTING.md."""

	def test_fields_have_labels_and_unique_keys(self):
		for kind, specs in c.FIELD_SPECS.items():
			keys = [s.key for s in specs]
			self.assertEqual(len(keys), len(set(keys)), kind)
			for s in specs:
				self.assertTrue(s.label.strip(), f"{kind}.{s.key} has no label")

	def test_authors_field_comes_first(self):
		for kind, specs in c.FIELD_SPECS.items():
			if kind == "ai":
				continue  # AI output has no author; the tool name comes first
			self.assertEqual(specs[0].key, "authors", kind)

	def test_dialog_has_access_keys_for_main_controls(self):
		src = (ROOT / "core" / "citationPanel.py").read_text(encoding="utf-8")
		for label in ("&Category", "Citation &style", "Source &type", "&Generate citation", "How to &write it by hand"):
			self.assertIn(label, src)


if __name__ == "__main__":
	unittest.main()
