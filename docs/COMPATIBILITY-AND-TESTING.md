# Compatibility and testing

## Anki backend verification

Both packages were imported into disposable collections with the official Anki 26.9.4 backend. Each archive passed SQLite integrity and media hash checks. Both packages passed Check Media and re-exported with identical media bytes when checked in delivery order. The experiment retains a separate deck and uses the same note type as the modified English deck.

| Item | Verified result |
| --- | --- |
| Original deck | One original note and both original cards. The original note ID, GUID, four field values, card IDs and scheduling rows were preserved. The source APKG contained no media. |
| Card direction | The four original fields and original card order remain. The first question and reverse answer still generate the US English TTS tag. The description is in its original position with the requested four-corner box. |
| Supplement | The field exists only on the answer. The backend-rendered supplement follows the examples for populated notes and is absent for empty notes. |
| Experiment | Four notes and eight cards under `"B English "` (ID `1771872906243`). Its single-file note stores exactly `[Markdown: _english-zmd-comprehensive.md]` in the new field. The full document is a separate binary member in the package's media manifest. |
| Original type identity | The first four field names, IDs and ordinals match the original APKG. Both card templates retain their names and ordinals. Card 1 retains ID `123614990438350605`. Card 2 remains without an ID and Anki matches its exact original name, including its bidirectional control characters. |
| Existing original profile | With **Merge note types** enabled and **Update note types** set to **Always**, importing the experiment left one `B English ` note type, five notes and ten cards. It preserved both original card rows. Reimporting the experiment left the counts unchanged. Without **Merge note types**, the import reproduced the note-type fork. |
| Earlier standalone experiment | Importing the revised experiment with merging enabled and **Update notes** set to **Never** moved all four earlier test notes to the original type, preserved their card IDs and ordinals, and removed the now-unused standalone type in the test profile. |
| Both updated decks | A clean collection accepted both packages in either order with the default import settings. The two decks shared one note type from the start. |
| Media management | An unlisted underscore file stayed out of Check Media's unused list and was omitted from a deck export. Adding a static declaration to the template caused the same file to export. The supplied APKGs already declare all bundled assets. |

[Check Media rules](https://docs.ankiweb.net/media.html) · [Anki’s merge rules](https://docs.ankiweb.net/importing/packaged-decks.html) · [Field and template matching in Anki’s source](https://github.com/ankitects/anki/blob/main/rslib/src/notetype/merge.rs)

## Chromium verification

Chrome 158.0.8127.38 ran the bundled scripts at a 390-pixel mobile viewport. The test supplied all local assets through intercepted requests and rejected off-origin requests. The file access test used an actual `file://` document with Chromium’s local-file access flag. No live HTTP service or CDN was involved.

- Empty and editor-whitespace-only fields, formatted inline Markdown, single in-place file, mixed ordering, multiple independent buttons and a customizable collapsible inline section.
- No requests for closed attachments. Each file loaded on first open. Reopening reused the rendering. The missing-file diagnostic identified the filename and the retry succeeded when the file became available.
- Light and night styles, Persian and English direction, table and nested list rendering, task lists, C++ and Python highlighting, relative local PNG, document heading links, and scoped raw HTML and CSS.
- Native Anki delimiters, dollar delimiters, math and chemistry using MathJax 3.2.2 with Anki-style configuration, and literal delimiters inside code. Both Mermaid fixture diagrams rendered in the expanded attachment with SVG styling.
- Consecutive reviews in the same document, filename labels outside the rendered content, removal of executable markup in rendered Markdown, and blocked remote image loads. The browser harness exercises client rendering. It does not exercise a phone or the Anki desktop reviewer application.

## AnkiDroid source checks and open verification

AnkiDroid 2.25.0’s reviewer gives the card a local media base URL and loads bundled MathJax when the answer HTML contains TeX delimiters. A hidden attribute in the answer supplies that signal even when the math occurs only inside an external Markdown file. The renderer places the result in Light DOM for native MathJax and queues scoped typesetting after it becomes visible. The Markdown bundle disables Zero-md’s KaTeX extension. Mermaid’s separate optional formula-label implementation is outside the native MathJax path.

The current reviewer sources and the earlier file-URL issue informed the plain-script loading and local HTTP/file transports. The attachment picker walkthrough follows the published 2.25.0 settings, chooser and media registration. No physical Android device or Android emulator was available for this work. Import and review inside AnkiDroid, the picker flow on a phone, audio playback, and live AnkiWeb synchronization remain unverified. The scripts were built for Chromium/WebView 105 or later and were exercised on version 158.

[AnkiDroid 2.25.0 card rendering](https://github.com/ankidroid/Anki-Android/blob/v2.25.0/AnkiDroid/src/main/java/com/ichi2/anki/cardviewer/AndroidCardRenderContext.kt) · [AnkiDroid file-URL issue](https://github.com/ankidroid/Anki-Android/issues/16373) · [AnkiDroid local media handler](https://github.com/ankidroid/Anki-Android/blob/main/AnkiDroid/src/main/java/com/ichi2/anki/ViewerResourceHandler.kt) · [Anki native math](https://docs.ankiweb.net/math.html)

## Supported scope

- The renderer runs the upstream Zero-md 3.1.9 element with local Marked extensions and Highlight.js. The Mermaid 12.4.0 bundle loads on the first visible diagram. It includes its own required Marked major version for diagram labels. DOMPurify’s code is shared. Normal card text uses system fonts and equations use Anki’s installed MathJax fonts.
- Put custom directives on standalone lines. Inline editor line-break markup and typed literal HTML can be indistinguishable. A raw `.md` attachment preserves exact source bytes, including unusual HTML examples and indentation.
- Raw HTML direction attributes and safe inline styles work. Embedded styles are scoped to their own rendered section. Network-loading CSS, scripts, frames, forms and remote image sources are filtered. Mermaid runs in strict mode, renders its diagrams in isolated SVG, and ignores per-document initialization and theme configuration. Advanced Mermaid labels and extensions beyond the included examples were unverified.
- Treat raw note HTML, third-party Markdown and TeX as trusted inputs. HTML filtering reduces exposure during rendering. Anki note fields, CSS, native MathJax and Mermaid do not constitute a general-purpose security sandbox. [MathJax safety options](https://docs.mathjax.org/en/v3.2/options/safe.html)
