import argparse
import html
import re
import tempfile
import zipfile
from pathlib import Path

import zstandard
from anki.collection import Collection, DeckIdLimit
from anki.import_export_pb2 import ExportAnkiPackageOptions

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "decks"
ORIGINAL = ROOT / "english-20261201121549.apkg"
NOTETYPE_ID = 1771872906243
NOTETYPE_NAME = "B English "
EXPERIMENT_DECK = "English - Markdown Experiment"
FIELD = "Extra description"
ORIGINAL_FIELDS = ["Front", "Back", "description", "Example"]
MEDIA = ("_english-zmd.js", "_english-zmd-mermaid.js", "_english-zmd-licenses.txt")
FIXTURES = ("_english-zmd-comprehensive.md", "_english-zmd-second.md", "_english-zmd-sample.png")
ORIGINAL_DESCRIPTION = '<div class="description"> # {{description}} #</div>'
INLINE = r"""### Surmount

This word is commonly used in **formal** contexts. فارسی with English.

- Surmount an obstacle
    - *An example*
- [x] Surmount a difficulty

\( E = mc^2 \) and \( \ce{2H2 + O2 -> 2H2O} \).

\[
\int_0^1 x^2\,dx = \frac{1}{3}
\]

Inline code remains literal: """ + chr(96) + r"\(x\)" + chr(96) + "."
COLLAPSE = """<details class="extra-md-collapse">
<summary>Show usage notes — نکته‌ها</summary>

# Additional information

This is **inline Markdown**.

- Surmount a difficulty
- Surmount an obstacle

</details>"""
MIXED = """The following attachments expand independently.

[Collapsible_Markdown:_english-zmd-comprehensive.md]

This line stays between the two attachments.

[Collapsible_Markdown: _english-zmd-second.md]

[Markdown:_english-zmd-second.md]

The following file is intentionally absent.

[Collapsible_Markdown: _english-zmd-missing.md]

""" + COLLAPSE


def read_source(name):
    return (ROOT / "renderer" / name).read_text(encoding="utf-8").rstrip()


def with_markdown(collection, model):
    assert [field["name"] for field in model["flds"]] == ORIGINAL_FIELDS
    field = collection.models.new_field(FIELD)
    field.pop("id", None)
    collection.models.add_field(model, field)
    description = read_source("description.html")
    answer = read_source("answer.html")
    assert len(model["tmpls"]) == 2
    changed = 0
    for template in model["tmpls"]:
        for side in ("qfmt", "afmt"):
            changed += template[side].count(ORIGINAL_DESCRIPTION)
            template[side] = template[side].replace(ORIGINAL_DESCRIPTION, description)
        template["afmt"] += "\n\n" + answer
    assert changed == 2
    declarations = "\n".join(f'<img src="{name}">' for name in FIXTURES)
    model["tmpls"][0]["afmt"] += f"\n<!-- Experiment media for Anki deck export:\n{declarations}\n-->"
    css, plain = re.subn(r"(?m)^\.description \{[^}]+\}", lambda _: read_source("description.css"), model["css"])
    css, dark = re.subn(r"(?m)^\.nightMode \.description,[\s\S]*?^}", lambda _: read_source("description-night.css"), css)
    assert (plain, dark) == (1, 1)
    model["css"] = css + "\n\n" + read_source("supplement.css") + "\n"
    return model


def source_collection(package, target):
    with zipfile.ZipFile(package) as archive:
        names = set(archive.namelist())
        assert names == {"collection.anki21b", "collection.anki2", "media", "meta"}, (
            "Unexpected source media or package layout. Inspect before packaging."
        )
        decompress = zstandard.ZstdDecompressor()
        assert not decompress.decompress(archive.read("media"), max_output_size=1024)
        target.write_bytes(decompress.decompress(archive.read("collection.anki21b"), max_output_size=100_000_000))
    return Collection(str(target))


def add_media(collection, directory, filenames):
    for name in filenames:
        assert collection.media.write_data(name, (ROOT / directory / name).read_bytes()) == name


def export(collection, target, deck_id):
    options = ExportAnkiPackageOptions(with_media=True, with_scheduling=True, with_deck_configs=True)
    return collection.export_anki_package(out_path=str(target), options=options, limit=DeckIdLimit(deck_id))


def export_templates(model):
    folder = ROOT / "templates"
    folder.mkdir(exist_ok=True)
    for template in model["tmpls"]:
        card = template["ord"] + 1
        for side, key in (("question", "qfmt"), ("answer", "afmt")):
            (folder / f"card-{card}-{side}.html").write_text(template[key] + "\n", encoding="utf-8")
    (folder / "styling.css").write_text(model["css"], encoding="utf-8")
    (folder / "collapsible-inline.html").write_text(COLLAPSE + "\n", encoding="utf-8")


def make_experiment(collection, model, original_fields):
    deck_id = collection.decks.id(EXPERIMENT_DECK)
    # Reuse the previously shipped note GUIDs so Anki can migrate those notes
    # and their existing cards from the old standalone note type.
    tests = [
        ("JC+/%<PDH}", "Empty supplementary field", ""),
        ("J8QP>P/cd{", "Inline Markdown only", html.escape(INLINE).replace("\n", "<br>")),
        ("w%r{F|JF&0", "Single in-place file", "[Markdown: _english-zmd-comprehensive.md]"),
        ("Qi*~ELR-1Z", "Mixed and lazy attachments", MIXED),
    ]
    for guid, title, source in tests:
        note = collection.new_note(model)
        note.guid = guid
        note.fields = [f"{original_fields[0].strip()} — {title}", *original_fields[1:], source]
        collection.add_note(note, deck_id)
    add_media(collection, "fixtures", FIXTURES)
    assert export(collection, OUT / "english-markdown-experiment.apkg", deck_id) == len(tests)


def main(package):
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        collection = source_collection(package, temp / "original.anki2")
        try:
            original_model = collection.models.get(NOTETYPE_ID)
            assert original_model and original_model["name"] == NOTETYPE_NAME
            original_note, = collection.models.nids(original_model["id"])
            note = collection.get_note(original_note)
            original_fields = note.fields[:]
            deck_ids = {card.did for card in note.cards()}
            deck_id, = deck_ids
            before_cards = collection.db.all("select * from cards order by id")
            edited_model = with_markdown(collection, original_model)
            collection.models.update_dict(edited_model)
            model = collection.models.get(edited_model["id"])
            assert collection.get_note(original_note).fields == original_fields + [""]
            assert collection.db.all("select * from cards order by id") == before_cards
            add_media(collection, "runtime", MEDIA)
            assert export(collection, OUT / "english-markdown.apkg", deck_id) == 1
            export_templates(model)
            make_experiment(collection, model, original_fields)
        finally:
            collection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the offline English Markdown packages")
    parser.add_argument("original", type=Path, nargs="?", default=ORIGINAL)
    main(parser.parse_args().original)
