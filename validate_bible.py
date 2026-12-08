#!/usr/bin/env python3
"""Structural validator for the 73-book Coptic Orthodox Bible JSON dataset.

This checks file/index integrity and verse structure. It deliberately does not
claim textual agreement with St-Takla or another Bible edition.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
BIBLE_DIR = ROOT / "data" / "bible"
EXPECTED_BOOKS = 73
EXPECTED_DEUTEROCANONICAL_NUMS = {17, 18, 25, 26, 30, 45, 46}


class DuplicateJSONKey(ValueError):
    pass


def no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateJSONKey(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream, object_pairs_hook=no_duplicate_keys)


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    index_path = BIBLE_DIR / "books.json"

    if not index_path.is_file():
        print("FAIL: data/bible/books.json is missing", file=sys.stderr)
        return 1

    try:
        books = read_json(index_path)
    except (OSError, UnicodeError, json.JSONDecodeError, DuplicateJSONKey) as exc:
        print(f"FAIL: cannot parse books.json: {exc}", file=sys.stderr)
        return 1

    if not isinstance(books, list):
        print("FAIL: books.json root must be an array", file=sys.stderr)
        return 1
    if len(books) != EXPECTED_BOOKS:
        errors.append(f"books.json has {len(books)} entries; expected {EXPECTED_BOOKS}")

    nums: list[int] = []
    ids: list[str] = []
    indexed: dict[int, dict[str, Any]] = {}
    for position, book in enumerate(books, 1):
        if not isinstance(book, dict):
            errors.append(f"books.json entry {position} is not an object")
            continue
        num = book.get("num")
        book_id = book.get("id")
        name = book.get("name")
        if not isinstance(num, int) or isinstance(num, bool):
            errors.append(f"books.json entry {position}: num must be an integer")
            continue
        nums.append(num)
        if num in indexed:
            errors.append(f"books.json: duplicate book num {num}")
        indexed[num] = book
        expected_id = f"{num:02d}"
        if book_id != expected_id:
            errors.append(f"book {num}: id {book_id!r} does not match {expected_id!r}")
        if not isinstance(book_id, str):
            errors.append(f"book {num}: id must be a string")
        ids.append(str(book_id))
        if not isinstance(name, str) or not name.strip():
            errors.append(f"book {num}: name is missing or empty")
        expected_testament = "ot" if num <= 46 else "nt"
        if book.get("testament") != expected_testament:
            errors.append(f"book {num}: testament must be {expected_testament!r} for this 73-book order")
        if not isinstance(book.get("deu"), bool):
            errors.append(f"book {num}: deu must be boolean")
        if not isinstance(book.get("chapters"), int) or book.get("chapters", 0) < 1:
            errors.append(f"book {num}: chapters must be a positive integer")

    if nums != list(range(1, EXPECTED_BOOKS + 1)):
        errors.append("books.json num values must be ordered consecutively from 1 to 73")
    if len(set(ids)) != len(ids):
        errors.append("books.json contains duplicate book ids")
    actual_deu_nums = {num for num, meta in indexed.items() if meta.get("deu") is True}
    if actual_deu_nums != EXPECTED_DEUTEROCANONICAL_NUMS:
        errors.append(
            "deuterocanonical flags do not match the expected indexed books "
            f"{sorted(EXPECTED_DEUTEROCANONICAL_NUMS)}; found {sorted(actual_deu_nums)}"
        )

    expected_files = {f"{n:02d}.json" for n in range(1, EXPECTED_BOOKS + 1)}
    actual_files = {p.name for p in BIBLE_DIR.glob("*.json") if p.name != "books.json"}
    for missing in sorted(expected_files - actual_files):
        errors.append(f"missing Bible data file: {missing}")
    for extra in sorted(actual_files - expected_files):
        warnings.append(f"unexpected JSON file in data/bible: {extra}")

    total_chapters = 0
    total_verses = 0
    deuterocanonical = 0

    for num in range(1, EXPECTED_BOOKS + 1):
        meta = indexed.get(num)
        path = BIBLE_DIR / f"{num:02d}.json"
        if not path.is_file() or meta is None:
            continue
        try:
            data = read_json(path)
        except (OSError, UnicodeError, json.JSONDecodeError, DuplicateJSONKey) as exc:
            errors.append(f"{path.relative_to(ROOT)}: invalid JSON: {exc}")
            continue

        if not isinstance(data, dict):
            errors.append(f"{path.relative_to(ROOT)}: root must be an object")
            continue
        for field in ("num", "id", "name", "testament", "deu"):
            if data.get(field) != meta.get(field):
                errors.append(
                    f"{path.relative_to(ROOT)}: {field}={data.get(field)!r} "
                    f"does not match books.json value {meta.get(field)!r}"
                )

        chapters = data.get("chapters")
        if not isinstance(chapters, list):
            errors.append(f"{path.relative_to(ROOT)}: chapters must be an array")
            continue
        expected_chapters = meta.get("chapters")
        if len(chapters) != expected_chapters:
            errors.append(
                f"{path.relative_to(ROOT)}: has {len(chapters)} chapters; "
                f"index expects {expected_chapters}"
            )
        total_chapters += len(chapters)
        if meta.get("deu") is True:
            deuterocanonical += 1

        for chapter_no, chapter in enumerate(chapters, 1):
            where = f"{path.relative_to(ROOT)} chapter {chapter_no}"
            if not isinstance(chapter, dict):
                errors.append(f"{where}: chapter must be an object")
                continue
            verses = chapter.get("verses")
            if not isinstance(verses, list):
                errors.append(f"{where}: verses must be an array")
                continue
            if not verses:
                errors.append(f"{where}: empty chapter")
                continue

            seen: set[int] = set()
            previous: int | None = None
            previous_verse: dict[str, Any] | None = None
            gaps: list[int] = []
            for position, verse in enumerate(verses, 1):
                if not isinstance(verse, dict):
                    errors.append(f"{where} verse item {position}: must be an object")
                    continue
                n = verse.get("n")
                text = verse.get("t")
                if not isinstance(n, int) or isinstance(n, bool) or n < 1:
                    errors.append(f"{where} verse item {position}: n must be a positive integer")
                    continue
                if n in seen:
                    errors.append(f"{where}: duplicate verse number {n}")
                seen.add(n)
                if previous is not None:
                    if n <= previous:
                        errors.append(f"{where}: verse numbers are not strictly increasing at {n}")
                    elif n > previous + 1:
                        has_combined_label = bool(
                            (previous_verse and previous_verse.get("label")) or verse.get("label")
                        )
                        if not has_combined_label:
                            gaps.extend(range(previous + 1, n))
                previous = n
                previous_verse = verse
                if not isinstance(text, str) or not text.strip():
                    errors.append(f"{where} verse {n}: text is missing or empty")
                if "label" in verse and (not isinstance(verse["label"], str) or not verse["label"].strip()):
                    errors.append(f"{where} verse {n}: label must be a non-empty string when present")
                total_verses += 1

            # Gaps can be legitimate edition-specific combined/split numbering.
            # Report them for human review; never silently renumber Scripture.
            if gaps:
                warnings.append(
                    f"{where}: non-consecutive verse numbering {gaps[:12]}"
                    + (" ..." if len(gaps) > 12 else "")
                )

    if deuterocanonical == 0:
        errors.append("no books are marked deu=true; check deuterocanonical metadata")

    print(f"Bible structural validation: {len(books)} indexed books")
    print(f"Files checked: {sum((BIBLE_DIR / f'{n:02d}.json').is_file() for n in range(1, EXPECTED_BOOKS + 1))}/73")
    print(f"Chapters checked: {total_chapters}")
    print(f"Verse records checked: {total_verses}")
    print(f"Deuterocanonical books marked: {deuterocanonical}")
    print(f"Errors: {len(errors)} | Warnings: {len(warnings)}")
    for item in warnings:
        print(f"WARNING: {item}")
    for item in errors:
        print(f"FAIL: {item}", file=sys.stderr)

    if errors:
        return 1
    print("PASS: Bible JSON structure is internally consistent.")
    print("NOTE: This validator does not verify verse wording against St-Takla.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
