# Scholastic Writing

Citations are fiddly. Where does the year go? Is the journal name italic? Comma or period after the title? Scholastic Writing answers all of that for you, and teaches you the rules while it does.

Pick your field of study, pick a citation style, and fill in labeled fields. You get a correctly ordered, correctly punctuated citation that you can copy straight into Word with its italics, bold, and superscript intact. Every citation also comes with a piece-by-piece walkthrough of how to write it by hand.

It's built for keyboard and screen reader users from the ground up, and it comes two ways:

- **NVDA add-on.** Open it from anywhere with NVDA+Alt+W.
- **Standalone Windows app.** Works with NVDA, JAWS, and Narrator.

## Styles

Choose a category first, and the style list shows only the styles that field uses.

| Category | Styles |
| --- | --- |
| Humanities: English, history, philosophy, arts | MLA 9, Chicago 18, Turabian 9 |
| Social sciences: psychology, education, sociology | APA 7, ASA 7, Chicago 18, Harvard |
| Business and general use | APA 7, Harvard |
| Health: medicine, nursing, public health | AMA 11, APA 7 |
| Natural sciences: chemistry, biology | ACS, CSE 9 (citation-sequence) |
| Engineering and computer science | IEEE |

Chicago and Turabian use notes and bibliography. Harvard follows Cite Them Right. Every style covers books, journal articles, and web pages.

## Install the NVDA add-on

Once it's approved, you'll be able to install it from the NVDA Add-on Store: press NVDA+N, then T, then A, and search for Scholastic Writing.

To install it by hand:

1. Download the `.nvda-addon` file from the [Releases page](https://github.com/blindgeek1989/Scholastic-Writer/releases).
2. Press Enter on the file in File Explorer. NVDA asks whether to install it.
3. Restart NVDA when asked.
4. Press NVDA+Alt+W, or open the NVDA menu and go to Tools, then Scholastic Writing citation builder.

Requires NVDA 2026.1 or later.

## Using it

1. Choose a **Category**, then a **Citation style**, then a **Source type**: book, journal article, or web page.
2. Tab through the fields. Each label says whether the field is required and gives an example.
3. In **Authors**, type one author per line, last name first: `Smith, Jane Ann`. For an organization, type its name with no comma.
4. Press Enter in any one-line field, or press Alt+G, to generate.
5. Focus moves to the first result. Tab to its **Copy** button and press Space, then paste into Word with Control+V.
6. Read **How to write it by hand** (Alt+W) to learn what each piece is and why it's there.

If something's missing, your screen reader says what to fix and moves you to that field.

| Key | Goes to |
| --- | --- |
| Alt+C | Category |
| Alt+S | Citation style |
| Alt+T | Source type |
| Alt+G | Generate citation |
| Alt+L | Clear fields |
| Alt+W | How to write it by hand |

## Run the standalone app

With Python 3.11 or later:

```
pip install -r app/requirements.txt
python app/scholastic_writing.py
```

To build `ScholasticWriting.exe`, run `app\build_exe.bat` from the project folder on Windows. The program is created in `dist`.

## Build the add-on

```
python build.py
```

This copies the shared code from `core/` into the add-on and creates `dist/scholasticWriting-<version>.nvda-addon`.

## Test

```
python -m unittest discover tests
```

- `tests/test_engine.py` checks the citation rules for every style.
- `tests/test_screens.py` drives the real screens: tab order, labels, access keys, and where focus lands. It needs wxPython and a display. On Linux, run it under `xvfb-run`.
- `TESTING.md` is the hands-on keyboard checklist for NVDA and JAWS.

## Project layout

- `core/citationEngine.py`: all the citation rules. No NVDA or wx code.
- `core/citationPanel.py`: the shared screen used by both the add-on and the app.
- `addon/`: the NVDA add-on.
- `app/`: the standalone app.
- `docs/`: release notes and the publishing guide.

## Things to check yourself

- Title capitalization is kept exactly as you type it. The walkthrough tells you whether your style wants sentence case or title case.
- IEEE, AMA, ACS, and CSE prefer the journal's official short name, like J. Chem. Educ. Type it that way if you know it.
- Numbered styles show reference number 1. Change it to the source's number in your paper.
- Your instructor's rules always win.

## Feedback

Found a citation that looks wrong, or a spot that's hard to use with your screen reader? [Open an issue](https://github.com/blindgeek1989/Scholastic-Writer/issues) and tell me the style, the source type, and what you expected. I'm happy to help.

## License

Scholastic Writing is free software under the GNU General Public License, version 2 or later. See [COPYING.txt](COPYING.txt).

Copyright (C) 2026 Aaron Linson
