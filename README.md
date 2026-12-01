# Markdown for B English

## Import the deck

- [Modified English deck](decks/english-markdown.apkg) contains the original note and both review directions. It appends the **Extra description** field after the four original fields. The original note has this field empty.
- [Markdown Experiment](decks/english-markdown-experiment.apkg) keeps the experiment in the **English - Markdown Experiment** deck and uses the same note type as the modified English deck. Four test notes cover an empty field, inline Markdown, a single in-place file, and mixed attachments. Each note has both review directions.

Both packages use `"B English "`, including its trailing space, and note type ID `1771872906243`. They share the original field and template identities. Choose the experiment to add the test notes, or import both packages to keep both decks under one Markdown-enabled note type.

Open the APKG on Android and select AnkiDroid, or use AnkiDroid’s **Import** menu. If your collection has the original four-field note type, open **Updates**, enable **Merge note types**, and set **Update note types** to **Always**. The extra field changes the schema, so the default import creates a second type. If you already have the earlier standalone Markdown Experiment, use the same merge settings and set **Update notes** to **Never** to keep your edits to the sample notes. The supplied earlier sample notes are matched by their original GUIDs. If your Android import screen lacks the merge switch, merge in Anki Desktop and follow the full-sync prompt. [Anki package import manual](https://docs.ankiweb.net/importing/packaged-decks.html) · [AnkiDroid import manual](https://docs.ankidroid.org/manual.html)

## Author inline Markdown

Type or paste Markdown as text into **Extra description**. Use blank lines around paragraphs, headings, lists and fenced code. The field appears below the examples after you show the answer in either direction.

~~~markdown
This word is commonly used in formal contexts.

**Usage:**

- Surmount an obstacle
- Surmount a difficulty

فرمول در متن فارسی \( E = mc^2 \).
~~~

For literal HTML tags in code, escape ambiguous editor markup such as a literal `<br>` as `&lt;br&gt;`, or use a `.md` file to preserve the original bytes. In Anki Desktop, use **Edit HTML** when you want actual HTML, such as the collapsible wrapper. On AnkiDroid, enter the wrapper as raw HTML in the field’s text editor. [Anki editor manual](https://docs.ankiweb.net/editing.html) · [AnkiDroid newline conversion](https://github.com/ankidroid/Anki-Android/blob/v2.25.0/AnkiDroid/src/main/java/com/ichi2/anki/servicelayer/NoteService.kt)

### Optional collapsible inline Markdown

Copy this HTML into the field and replace the text inside `<summary>` with your button label. Leave a blank line before the Markdown body.

~~~html
<details class="extra-md-collapse">
<summary>Show additional information</summary>

# Additional information

This is **raw Markdown**.

- Example one
- Example two

</details>
~~~

## Attach Markdown files

Save the file as UTF-8 with a unique underscore-prefixed name such as `_usage.md`. It must be present in Anki’s `collection.media` directory. Put each reference on its own line, between any inline paragraphs. A space after the colon is optional.

~~~markdown
This word is mostly used in formal contexts.

[Collapsible_Markdown: _usage.md]

[Markdown:_examples.md]
~~~

`[Collapsible_Markdown: _usage.md]` creates a closed button. Its first expansion loads the file and displays it below the button. Each button works independently, and reopening reuses the rendered content during the current review. `[Markdown: _examples.md]` renders when the answer opens and shows a plain filename label above the document.

Use the filename as it appears in the media folder, including its extension and any spaces. Use a filename by itself, without a folder, URL, or URL encoding. Keep images referenced by the Markdown alongside the `.md` file, and use relative filenames in the document.

### AnkiDroid attachment button

These steps follow the published AnkiDroid 2.25.0 source. See the [testing report](docs/COMPATIBILITY-AND-TESTING.md) for device verification status.

1. Save `_usage.md` in a location visible to Android’s Files picker, such as Downloads.
2. In AnkiDroid, enable **Settings → Advanced → Allow all files in media imports**.
3. Edit the note. Tap the attachment icon next to **Extra description**, choose **Add audio clip**, and select `_usage.md` in the Files picker. Confirm with the editor’s checkmark. The picker copies the file into collection media. A Markdown file requires no playable audio preview.
4. Replace the inserted `[sound:_usage.md]` tag with `[Markdown: _usage.md]` or `[Collapsible_Markdown: _usage.md]`, then save the note. If the picker changes the filename because another file already uses the name, use the name shown in the inserted tag.
5. If the device’s picker still filters out `.md`, put the file into `collection.media` through Anki Desktop and sync with **Fetch media on sync** enabled on AnkiDroid.

[AnkiDroid attachment editor](https://github.com/ankidroid/Anki-Android/blob/v2.25.0/AnkiDroid/src/main/java/com/ichi2/anki/multimedia/AudioVideoFragment.kt) · [File-picker setting](https://github.com/ankidroid/Anki-Android/blob/v2.25.0/AnkiDroid/src/main/res/xml/preferences_advanced.xml) · [Media registration](https://github.com/ankidroid/Anki-Android/blob/v2.25.0/AnkiDroid/src/main/java/com/ichi2/anki/noteeditor/NoteEditorMultimediaController.kt)

### Check Media, sync and deck export

- **Check Media** protects files with a leading underscore from being listed as unused. A missing custom attachment is reported on the card when its renderer tries to load it. [Anki media manual](https://docs.ankiweb.net/media.html)
- **Sync** transfers collection media when media sync is enabled. Keep the same filename on every device and let media sync finish before reviewing offline. [AnkiDroid sync manual](https://docs.ankidroid.org/manual.html)
- **Deck export** needs a static filename declaration. Append an HTML comment like the following at the bottom of either answer template, listing each Markdown file and each local image it uses. Then export with **Include Media** checked. Keep only the custom directives in **Extra description**. The shared note type already declares the test assets. A later export of either deck may include these assets if the experiment is installed in the same collection. [Anki deck export manual](https://docs.ankiweb.net/exporting.html) · [Anki media gathering source](https://github.com/ankitects/anki/blob/main/rslib/src/notetype/mod.rs)

~~~html
<!-- Files to include in deck export
<img src="_usage.md">
<img src="_examples.md">
<img src="_diagram.png">
-->
~~~

## Math and diagrams

Use `\( ... \)` or `\[ ... \]` for Anki MathJax, and `\ce{...}` inside either for chemistry. `$...$` and `$$...$$` also work in Markdown. Backtick code spans and fenced code keep their delimiters literal. A `mermaid` fence renders a diagram when its section is visible. [Anki MathJax manual](https://docs.ankiweb.net/math.html)

## Build and verify

The folder includes the unchanged source APKG, both generated [decks](decks/), editable [renderer source](renderer/), built [runtime assets](runtime/), generated [card templates](templates/), and standalone [test fixtures](fixtures/). `runtime/` contains the third-party notices.

Use Node.js 22.12 or later and Python 3.10 or later from the project root. Use Chrome or install Chromium with `python -m playwright install chromium`. Set `ANKI_ZMD_CHROMIUM` to use a particular Chromium executable. The packages themselves contain the runtime needed for review.

~~~sh
npm ci --ignore-scripts
npm run build
python -m pip install -r requirements-dev.txt
python tools/package_decks.py
python tools/verify_packages.py
python tools/test_renderer.py
~~~

To repeat the migration test with the earlier standalone deck, pass its path to `python tools/verify_packages.py --previous-experiment`.
