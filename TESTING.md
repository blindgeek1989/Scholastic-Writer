# Keyboard test checklist

Run on Windows, keyboard only. Note what the screen reader speaks at each step. Run the add-on section with NVDA. Run the app section with both NVDA and JAWS.

## NVDA add-on

1. Press NVDA+Alt+W. The dialog opens with focus on Category.
2. Open the NVDA menu with NVDA+N, go to Tools, and choose Scholastic Writing citation builder. The same dialog comes forward instead of a second copy.
3. Press Escape. The dialog closes. Reopen it. The last category, style, and source type are selected.

## Both the add-on and the app

1. Tab through every control, then Shift+Tab back. Each one has a spoken name, and the order is: Category, Citation style, Source type, DOI or ISBN to look up, Look up, the fields, Generate citation, Fix title case, Clear fields, Add to bibliography, Bibliography, How to write it by hand.
2. Try each access key: Alt+C, Alt+S, Alt+T, Alt+D, Alt+U, Alt+G, Alt+X, Alt+L, Alt+A, Alt+B, Alt+W.
3. On Category, press Down Arrow to Engineering and computer science. The screen reader says "1 style: IEEE". Tab to Citation style and confirm only IEEE is listed.
4. Change the source type with the arrow keys. The fields change, and anything already typed in a shared field, like Authors, stays.
5. Press Alt+G with every field empty. The screen reader says "Authors is required." and focus moves to Authors.
6. Type "last spring" as the date. The screen reader explains the format and focus moves to the date field.
7. Fill in a book and press Enter in the Publisher field. Focus moves to the first result and the screen reader reads it.
8. Tab to each Copy button and press Space. The screen reader says Copied, and names any italics, bold, or superscript.
9. Paste into Word with Control+V. Check the formatting: NVDA+F in NVDA, Insert+F in JAWS.
10. Choose ACS, journal article, and generate. Paste the reference into Word and confirm the year is bold and the volume is italic.
11. Choose AMA and copy the in-text citation. Paste into Word and confirm the 1 is superscript.
12. Read How to write it by hand with the arrow keys. Each piece has its text and its rule.
13. Type 10.1038/nature14539 in DOI or ISBN and press Enter. The screen reader says "Looking up," then "Found: Deep learning," and the journal fields are filled in.
14. Type 9780262035613 and press Enter. The book fields are filled in.
15. Type a title in all capital words, choose APA, and press Alt+X. The screen reader reads the title in sentence case.
16. Add three sources with Alt+A. Press Alt+B. Focus is on the Sources list, and the summary says 3 sources. Arrow through them.
17. In the Bibliography window, press Alt+P and paste into a new Word document. The heading is centered and each entry has a hanging indent.
18. Switch the style to IEEE, open the Bibliography again, and check that sources are numbered. Use Alt+U and Alt+D to move one.
19. Press Delete on a source, then Alt+A for Clear all, and answer No. Nothing else is removed.
20. Close and reopen. The bibliography is still there.
21. Try each new source type: chapter, news, video, podcast, report, thesis, and AI tool. Each one generates without errors.
22. Add-on: open NVDA's Settings, choose Scholastic Writing, turn off lookups, and confirm the DOI or ISBN box is unavailable. App: do the same under File, Options.

## App only

1. Open ScholasticWriting.exe. Focus is on Category.
2. Press F1. The help page opens in your browser.
3. With JAWS running, trigger an error and a copy. JAWS speaks both. Press Insert+Page Down to read the same message in the status bar.
4. Press Alt+F4 and reopen. The last category, style, and source type are remembered.
