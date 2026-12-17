# Scholastic Writing

Citations are fiddly. Where does the year go? Is the journal name italic? Comma or period after the title? Scholastic Writing answers all of that for you, and teaches you the rules while it does.

Pick your field of study, pick a citation style, and fill in labeled fields, or look the source up by DOI or ISBN. You get a correctly ordered, correctly punctuated citation that you can copy straight into Word with its italics, bold, and superscript intact. Add each source to a running bibliography as you go, then copy the whole References page at once. Every citation also comes with a piece-by-piece walkthrough of how to write it by hand.

It's built for keyboard and screen reader users from the ground up, and it comes two ways:

- **NVDA add-on.** Open it from anywhere with NVDA+Alt+W.
- **Standalone Windows app.** Works with NVDA, JAWS, and Narrator.

## Styles

Choose a category first, and the style list shows only the styles that field uses.

| Category | Styles |
| --- | --- |
| Humanities: English, history, philosophy, arts | MLA 9, Chicago 18 notes, Turabian 9 notes |
| Social sciences: psychology, education, sociology | APA 7, ASA 7, Chicago 18 author-date, Turabian 9 author-date, Harvard |
| Business and general use | APA 7, Harvard |
| Health: medicine, nursing, public health | AMA 11, APA 7 |
| Natural sciences: chemistry, biology | ACS, CSE 9 (citation-sequence), Chicago 18 author-date |
| Engineering and computer science | IEEE |

Harvard follows Cite Them Right. Every style covers ten source types: book, journal article, web page, chapter in an edited book, newspaper or magazine article, video, podcast episode, report, dissertation or thesis, and AI tool output such as ChatGPT.

## Install the NVDA add-on

Once it's approved, you'll be able to install it from the NVDA Add-on Store: press NVDA+N, then T, then A, and search for Scholastic Writing.

To install it by hand:

1. Download the `.nvda-addon` file from the [Releases page](https://github.com/blindgeek1989/Scholastic-Writer/releases).
2. Press Enter on the file in File Explorer. NVDA asks whether to install it.
3. Restart NVDA when asked.
4. Press NVDA+Alt+W, or open the NVDA menu and go to Tools, then Scholastic Writing citation builder.

Requires NVDA 2026.1 or later.

## Using it

1. Choose a **Category**, then a **Citation style**, then a **Source type**.
2. Have a DOI or ISBN? Type it in **DOI or ISBN to look up** and press Enter. The fields fill in for you, and your screen reader names anything still missing.
3. Tab through the fields. Each label says whether the field is required and gives an example. Press Alt+X to fix the title's capitalization for your style.
4. In **Authors**, type one author per line, last name first: `Smith, Jane Ann`. For an organization, type its name with no comma.
5. Press Enter in any one-line field, or press Alt+G, to generate.
6. Focus moves to the first result. Tab to its **Copy** button and press Space, then paste into Word with Control+V.
7. Press Alt+A to add the source to your bibliography. Press Alt+B to see the whole list in the current style and copy it as a finished page.
8. Read **How to write it by hand** (Alt+W) to learn what each piece is and why it's there.

If something's missing, your screen reader says what to fix and moves you to that field.

| Key | Goes to |
| --- | --- |
| Alt+C | Category |
| Alt+S | Citation style |
| Alt+T | Source type |
| Alt+D | DOI or ISBN to look up |
| Alt+U | Look up |
| Alt+G | Generate citation |
| Alt+X | Fix title case |
| Alt+L | Clear fields |
| Alt+A | Add to bibliography |
| Alt+B | Bibliography |
| Alt+W | How to write it by hand |

## Settings

In the add-on, open NVDA's Settings and choose Scholastic Writing. In the app, open File, then Options. Both let you choose whether focus moves to the result after generating, whether the style list is spoken when the category changes, and whether DOI and ISBN lookups may use the internet.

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

- `tests/test_engine.py` and `tests/test_new_features.py` check the citation rules for every style and source type, the bibliography, lookup parsing, and title case.
- `tests/test_screens.py` drives the real screens: tab order, labels, access keys, and where focus lands. It needs wxPython and a display. On Linux, run it under `xvfb-run`.
- `TESTING.md` is the hands-on keyboard checklist for NVDA and JAWS.

## Project layout

- `core/citationEngine.py`: all the citation rules. No NVDA or wx code.
- `core/citationPanel.py`: the shared screen and the Bibliography window, used by both the add-on and the app.
- `core/bibliography.py`: the saved bibliography list.
- `core/sourceLookup.py`: DOI lookup through Crossref and ISBN lookup through Open Library.
- `addon/`: the NVDA add-on.
- `app/`: the standalone app.
- `docs/`: release notes and the publishing guide.

## Things to check yourself

- Fix title case can't tell a person's or place's name from an ordinary word. Check names after using it.
- Lookups depend on Crossref and Open Library. Their records are sometimes incomplete, so check every field.
- IEEE, AMA, ACS, and CSE prefer the journal's official short name, like J. Chem. Educ. Type it that way if you know it.
- A single numbered citation shows reference number 1. The Bibliography window numbers sources for you.
- Your instructor's rules always win.

## Feedback

Found a citation that looks wrong, or a spot that's hard to use with your screen reader? [Open an issue](https://github.com/blindgeek1989/Scholastic-Writer/issues) and tell me the style, the source type, and what you expected. I'm happy to help.

## License

Scholastic Writing is free software under the GNU General Public License, version 2 or later. See [COPYING.txt](COPYING.txt).

Copyright (C) 2026 Aaron Linson
