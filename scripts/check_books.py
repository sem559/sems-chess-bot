"""List your openings and move books, and report any problems in them.

Usage: python scripts/check_books.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sems.books import BOOKS_DIR, discover_books, pgn_table  # noqa: E402
from sems.openings import USER_DIR, OpeningBook  # noqa: E402


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    book = OpeningBook.load_all()
    mine = [o for o in book.openings.values() if o.source != "built-in"]
    print(f"Openings: {len(book.openings) - len(mine)} built-in, {len(mine)} yours (from {USER_DIR})")
    for o in mine:
        print(f"  {o.name:<34} side={o.side:<5} {len(o.lines):>3} line(s)  [{o.source}]  id={o.id}")

    books = discover_books()
    print(f"\nMove books: {len(books)} (from {BOOKS_DIR})")
    for b in books:
        if b.kind == "games":
            start = time.perf_counter()
            positions = len(pgn_table(b.path))
            print(f"  {b.name:<34} PGN games: {positions} positions ({time.perf_counter() - start:.1f}s)  id={b.id}")
        else:
            print(f"  {b.name:<34} Polyglot  id={b.id}")

    if book.problems:
        print(f"\n{len(book.problems)} problem(s):")
        for p in book.problems:
            print(f"  ⚠ {p}")
        return 1
    print("\nNo problems found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
