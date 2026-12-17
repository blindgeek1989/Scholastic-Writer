# Changelog

## 0.2.0, 2026-12-17

### Added
- GPL version 2 license, included in the add-on as COPYING.txt.
- Standalone Windows app that works with NVDA, JAWS, and Narrator. Same screen as the add-on.
- Seven new styles: Turabian 9, ASA 7, Harvard (Cite Them Right), AMA 11, IEEE, ACS, and CSE 9.
- Category box above the style box. It sorts styles by field of study and filters the style list. The screen reader reads the styles in a category when you change it.
- Place of publication field for books, used by Turabian, ASA, IEEE, ACS, and CSE.
- Bold and superscript support, for ACS years and numbered in-text citations. Both copy into Word.
- Screen tests that drive the real controls for tab order, labels, access keys, and focus.

### Changed
- Tested NVDA version is now 2026.3. The manifest links to the GitHub repository.
- Chicago 18 notes now use the first author and et al. for three or more authors.
- The citation rules and the screen now live in `core/` and are shared by the add-on and the app.
- The add-on's Close button no longer has an access key. Escape closes, and Alt+C goes to Category.

### Fixed
- Citation style, Source type, and How to write it by hand now have their labels created before the control, so screen readers announce the right name.
- When the dialog opens, focus lands on Category instead of the surrounding panel.

## 0.1.0, 2026-12-16

### Added
- Citation builder dialog, opened with NVDA+Alt+W or from the Tools menu.
- APA 7, MLA 9, and Chicago 18 styles for books, journal articles, and web pages.
- "How to write it by hand" walkthrough for every citation, piece by piece, including what is italic.
- Copy buttons that keep italics when pasting into Word.
- Remembers the last style and source type.
