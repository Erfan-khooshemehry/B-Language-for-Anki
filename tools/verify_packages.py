import argparse
import hashlib
import re
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

import zstandard
from anki.collection import Collection
from anki.import_export_pb2 import ImportAnkiPackageOptions, ImportAnkiPackageRequest, MediaEntries

from package_decks import (
    EXPERIMENT_DECK, FIELD, FIXTURES, MEDIA, NOTETYPE_ID, NOTETYPE_NAME, ORIGINAL,
    ORIGINAL_DESCRIPTION, ORIGINAL_FIELDS, OUT, ROOT, export, read_source, source_collection,
)


def unpack(package):
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None
        decoder = zstandard.ZstdDecompressor()

        def decode(entry):
            with decoder.stream_reader(archive.read(entry)) as stream:
                return stream.read()

        manifest = MediaEntries.FromString(decode("media"))
        media = {}
        for index, entry in enumerate(manifest.entries):
            data = decode(str(index))
            assert len(data) == entry.size
            assert hashlib.sha1(data).digest() == entry.sha1
            assert entry.name not in media
            media[entry.name] = data
        return decode("collection.anki21b"), media


def import_package(collection, path, *, merge=False, preserve_notes=False):
    options = ImportAnkiPackageOptions(with_scheduling=True, with_deck_configs=True, merge_notetypes=merge)
    if merge:
        options.update_notetypes = 1
    if preserve_notes:
        options.update_notes = 2
    return collection.import_anki_package(ImportAnkiPackageRequest(package_path=str(path), options=options))


def check_model(original, model):
    assert (model["id"], model["name"]) == (NOTETYPE_ID, NOTETYPE_NAME)
    assert original["flds"] == model["flds"][:4]
    assert [field["name"] for field in model["flds"]] == ORIGINAL_FIELDS + [FIELD]
    assert model["sortf"] == original["sortf"]
    assert model["latexPre"] == original["latexPre"] and model["latexPost"] == original["latexPost"]
    assert len(model["tmpls"]) == 2
    box = read_source("description.html")
    css = model["css"].split("\n\n" + read_source("supplement.css"), 1)[0]
    for portion in ("description", "description-night"):
        new = read_source(f"{portion}.css")
        if portion == "description":
            pattern = r"(?m)^\.description \{[^}]+\}"
        else:
            pattern = r"(?m)^\.nightMode \.description,[\s\S]*?^}"
        old = re.search(pattern, original["css"]).group()
        css = css.replace(new, old)
    assert css == original["css"]
    for old, new in zip(original["tmpls"], model["tmpls"], strict=True):
        assert new["qfmt"].replace(box, ORIGINAL_DESCRIPTION) == old["qfmt"]
        base = new["afmt"].split("\n\n{{#Extra description}}")[0]
        assert base.replace(box, ORIGINAL_DESCRIPTION) == old["afmt"]
        assert (new["ord"], new["name"], new["id"]) == (old["ord"], old["name"], old["id"])
        assert new["bqfmt"] == old["bqfmt"] and new["bafmt"] == old["bafmt"]


def check_review(collection, note, *, empty):
    for card in note.cards():
        question = card.question()
        answer = card.answer()
        assert 'data-english-zmd-source>' not in question
        assert ('data-english-zmd-source>' in answer) != empty
        assert ('data-english-zmd-native-math="\\(\\)"' in answer) != empty
        if not empty:
            assert answer.index('class="example"') < answer.index('data-english-zmd-source>')
        assert answer.count('class="description-corner ') == 4
        assert question.count('class="description-corner ') == (0 if card.ord == 0 else 4)
        qtts, atts = card.question_av_tags(), card.answer_av_tags()
        speaking, silent = (qtts, atts) if card.ord == 0 else (atts, qtts)
        assert not silent and len(speaking) == 1
        assert speaking[0].lang == "en_US" and speaking[0].field_text == note.fields[0]


def check_shared_type(collection, expected_notes):
    names = [(model["id"], model["name"]) for model in collection.models.all()
             if model["name"].startswith("B English")]
    assert names == [(NOTETYPE_ID, NOTETYPE_NAME)], names
    assert collection.db.all("select mid, count(*) from notes group by mid") == [[NOTETYPE_ID, expected_notes]]
    assert collection.db.scalar("select count(*) from cards") == expected_notes * 2


def verify(original_path, previous_experiment=None):
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        original = source_collection(original_path, temp / "original.anki2")
        original_model = original.models.get(NOTETYPE_ID)
        assert original_model["name"] == NOTETYPE_NAME
        original_note, = [original.get_note(nid) for nid in original.models.nids(original_model["id"])]
        original_cards = original.db.all("select * from cards order by id")
        collection = Collection(str(temp / "roundtrip.anki2"))
        packages = {
            False: OUT / "english-markdown.apkg",
            True: OUT / "english-markdown-experiment.apkg",
        }
        try:
            for experimental, package in packages.items():
                data, archived = unpack(package)
                expected = set(MEDIA + FIXTURES if experimental else MEDIA)
                assert set(archived) == expected, set(archived)
                for name, contents in archived.items():
                    path = ROOT / ("runtime" if name in MEDIA else "fixtures") / name
                    assert contents == path.read_bytes()
                db_path = temp / "raw.anki2"
                db_path.write_bytes(data)
                raw_collection = Collection(str(db_path))
                try:
                    assert raw_collection.db.scalar("pragma integrity_check") == "ok"
                    check_shared_type(raw_collection, 4 if experimental else 1)
                    check_model(original_model, raw_collection.models.get(NOTETYPE_ID))
                finally:
                    raw_collection.close()
                with closing(sqlite3.connect(db_path)) as db:
                    fields = [row[0].split("\x1f") for row in db.execute("select flds from notes")]
                    if not experimental:
                        assert db.execute("select * from cards order by id").fetchall() == [tuple(row) for row in original_cards]
                        assert fields == [original_note.fields + [""]]
                    else:
                        assert sum(row[-1] == "[Markdown: _english-zmd-comprehensive.md]" for row in fields) == 1
                        assert all("the file is independently editable" not in row[-1] for row in fields)
                import_package(collection, package)
                check_shared_type(collection, 5 if experimental else 1)
                model = collection.models.get(NOTETYPE_ID)
                check_model(original_model, model)
                deck_id = collection.decks.id(EXPERIMENT_DECK if experimental else "english", create=False)
                note_ids = collection.db.list("select distinct nid from cards where did = ?", deck_id)
                notes = [collection.get_note(nid) for nid in note_ids]
                assert len(notes) == (4 if experimental else 1)
                for note in notes:
                    check_review(collection, note, empty=not note[FIELD])
                for name in expected:
                    assert (Path(collection.media.dir()) / name).read_bytes() == archived[name]
                assert expected <= set(collection._backend.extract_static_media_files(model["id"]))
                check = collection._backend.check_media()
                assert list(check.missing) == list(check.unused) == [], check
                path = temp / ("re-export-test.apkg" if experimental else "re-export-main.apkg")
                export(collection, path, deck_id)
                assert unpack(path)[1] == archived
            assert collection.get_note(original_note.id).guid == original_note.guid
            print("PASS archive integrity, original type and template identities, both answers, TTS, and separate Markdown media")
            print("PASS fresh import, media check, and deck re-export for both archives")

            # Demonstrate the practical difference between Check Media and deck export.
            path = Path(collection.media.dir()) / "_zmd-unlisted-verification.md"
            assert collection.media.write_data(path.name, b"verification only") == path.name
            assert path.name not in collection._backend.check_media().unused
            exp_deck = collection.decks.id("English - Markdown Experiment", create=False)
            unlisted_test = temp / "unlisted.apkg"
            export(collection, unlisted_test, exp_deck)
            assert path.name not in unpack(unlisted_test)[1]
            model["tmpls"][0]["afmt"] += f'\n<!-- <img src="{path.name}"> -->'
            collection.models.update_dict(model)
            declared_test = temp / "declared.apkg"
            export(collection, declared_test, exp_deck)
            assert unpack(declared_test)[1][path.name] == b"verification only"
            print("PASS underscore protects from unused-media reporting; template declaration is required for custom deck export")

            conflict = Collection(str(temp / "default-import.anki2"))
            try:
                import_package(conflict, original_path)
                import_package(conflict, packages[True])
                active = conflict.models.get(conflict.get_note(original_note.id).mid)
                assert len(active["flds"]) == 4
                assert sum(model["name"].startswith("B English ") for model in conflict.models.all()) == 2
                print("PASS reproduced the existing-profile conflict without Merge note types")
            finally:
                conflict.close()

            existing = Collection(str(temp / "existing.anki2"))
            try:
                import_package(existing, original_path)
                original_schedule = existing.db.all("select * from cards order by id")
                import_package(existing, packages[True], merge=True)
                check_shared_type(existing, 5)
                check_model(original_model, existing.models.get(NOTETYPE_ID))
                assert existing.get_note(original_note.id).fields == original_note.fields + [""]
                assert existing.db.all("select * from cards where nid = ? order by id", original_note.id) == original_schedule
                import_package(existing, packages[True], merge=True)
                check_shared_type(existing, 5)
                print("PASS experiment merges into the original collection and reimport is duplicate-free")
            finally:
                existing.close()

            reverse = Collection(str(temp / "reverse-order.anki2"))
            try:
                import_package(reverse, packages[True])
                import_package(reverse, packages[False])
                check_shared_type(reverse, 5)
                print("PASS both Markdown packages share one note type in either import order")
            finally:
                reverse.close()

            if previous_experiment:
                previous = Collection(str(temp / "previous-experiment.anki2"))
                try:
                    import_package(previous, original_path)
                    import_package(previous, previous_experiment)
                    old = previous.models.by_name("B English - Markdown Experiment")
                    old_ids = previous.models.nids(old["id"])
                    cards_before = {nid: [(card.id, card.ord) for card in previous.get_note(nid).cards()]
                                    for nid in old_ids}
                    import_package(previous, packages[True], merge=True, preserve_notes=True)
                    check_shared_type(previous, 5)
                    for nid, cards in cards_before.items():
                        note = previous.get_note(nid)
                        assert note.mid == NOTETYPE_ID
                        assert [(card.id, card.ord) for card in note.cards()] == cards
                    print("PASS the previously shipped independent experiment migrates without replacing its existing cards")
                finally:
                    previous.close()
        finally:
            original.close()
            collection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify the shared note type and packaged Markdown decks")
    parser.add_argument("original", type=Path, nargs="?", default=ORIGINAL)
    parser.add_argument("--previous-experiment", type=Path)
    args = parser.parse_args()
    verify(args.original, args.previous_experiment)
