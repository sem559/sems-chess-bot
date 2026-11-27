"""Your own openings (openings/*.pgn|json) and move books (books/*.bin|pgn)."""
import json
import random
import struct

import chess
import chess.polyglot
import pytest

from sems.books import discover_books, pgn_table
from sems.bot import SemsBot
from sems.config import BotSettings
from sems.openings import USER_DIR, OpeningBook, parse_line


# ---------- line parsing ----------

def test_parse_line_accepts_san_uci_and_move_numbers():
    expected = ("e2e4", "c7c5", "g1f3")
    assert parse_line("1. e4 c5 2. Nf3") == expected
    assert parse_line("e2e4 c7c5 g1f3") == expected
    assert parse_line("1.e4 c5 2.Nf3 *") == expected
    assert parse_line("e4 c5 g1f3") == expected  # mixed


@pytest.mark.parametrize("text, msg", [("1. e4 e4", "ply 2"), ("Nf6", "ply 1"), ("", "no moves"), ("1. e4 zz", "zz")])
def test_parse_line_rejects_bad_lines(text, msg):
    with pytest.raises(ValueError, match=msg):
        parse_line(text)


# ---------- loading your openings ----------

PGN = """[Event "My Jobava"]
[Side "white"]
[ECO "D00"]

1. d4 d5 (1... Nf6 2. Nc3) 2. Nc3 Nf6 3. Bf4 *

[Event "?"]
[Opening "Sicilian for fun"]
[Side "black"]

1. e4 c5 2. Nf3 d6 *

[Event "Starts from FEN"]
[SetUp "1"]
[FEN "8/8/8/4k3/8/8/4P3/4K3 w - - 0 1"]

1. Kd2 *
"""


def _user_dir(tmp_path, files: dict[str, str]):
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_loads_pgn_with_variations_and_sides(tmp_path):
    book = OpeningBook.load_all(_user_dir(tmp_path, {"mine.pgn": PGN}))
    mine = {o.name: o for o in book.openings.values() if o.source == "mine.pgn"}
    assert set(mine) == {"My Jobava", "Sicilian for fun"}
    jobava = mine["My Jobava"]
    assert jobava.side == "white" and jobava.eco == "D00" and jobava.id == "my-my-jobava"
    assert set(jobava.lines) == {("d2d4", "d7d5", "b1c3", "g8f6", "c1f4"), ("d2d4", "g8f6", "b1c3")}
    assert mine["Sicilian for fun"].side == "black"
    assert any("normal starting position" in p for p in book.problems)
    assert len(book.openings) == len(OpeningBook.load().openings) + 2  # built-ins still there


def test_loads_json_and_reports_bad_lines(tmp_path):
    data = [
        {"name": "My Caro", "side": "black", "lines": ["1. e4 c6 2. d4 d5", "1. e4 c6 2. Nf6"]},
        {"name": "No lines"},
        {"name": "Weird side", "side": "purple", "lines": ["d4"]},
    ]
    book = OpeningBook.load_all(_user_dir(tmp_path, {"rep.json": json.dumps(data)}))
    caro = book.get("my-my-caro")
    assert caro.lines == (("e2e4", "c7c6", "d2d4", "d7d5"),)  # the bad line is skipped, the good one kept
    assert book.get("my-weird-side").side == "any"
    problems = " | ".join(book.problems)
    assert "line 2" in problems and "Nf6" in problems and "needs a" in problems and "purple" in problems


def test_broken_json_file_does_not_crash(tmp_path):
    book = OpeningBook.load_all(_user_dir(tmp_path, {"oops.json": "{not json"}))
    assert book.problems and "oops.json" in book.problems[0]
    assert "italian" in book.openings


def test_duplicate_names_get_unique_ids(tmp_path):
    one = '[Event "Same"]\n\n1. e4 *\n\n[Event "Same"]\n\n1. d4 *\n'
    book = OpeningBook.load_all(_user_dir(tmp_path, {"a.pgn": one}))
    assert {"my-same", "my-same-2"} <= set(book.openings)


def test_user_opening_is_played_and_any_side_works_for_both_colors(tmp_path):
    book = OpeningBook.load_all(_user_dir(tmp_path, {"x.pgn": '[Event "Both"]\n\n1. c4 e5 2. g3 *\n'}))
    opening = book.get("my-both")
    assert opening.plays_as(chess.WHITE) and opening.plays_as(chess.BLACK)
    board = chess.Board()
    assert book.next_move(board, "my-both") == chess.Move.from_uci("c2c4")
    board.push_uci("c2c4")
    assert book.next_move(board, "my-both") == chess.Move.from_uci("e7e5")


def test_shipped_example_loads_cleanly():
    book = OpeningBook.load_all(USER_DIR)
    example = [o for o in book.openings.values() if o.source == "example.pgn"]
    assert len(example) == 1 and example[0].side == "white" and len(example[0].lines) == 4
    assert not [p for p in book.problems if "example.pgn" in p]


# ---------- move books ----------

def _polyglot_entry(board: chess.Board, uci: str, weight: int) -> bytes:
    move = chess.Move.from_uci(uci)
    raw = move.to_square | (move.from_square << 6)
    return struct.pack(">QHHI", chess.polyglot.zobrist_hash(board), raw, weight, 0)


def test_polyglot_book(tmp_path):
    start = chess.Board()
    (tmp_path / "tiny.bin").write_bytes(_polyglot_entry(start, "d2d4", 10))
    (tmp_path / "notes.txt").write_text("ignored")
    books = discover_books(tmp_path)
    assert [b.to_dict() for b in books] == [{"id": "tiny", "name": "tiny", "kind": "polyglot"}]
    assert books[0].choose(start) == chess.Move.from_uci("d2d4")
    after = chess.Board(); after.push_uci("e2e4")
    assert books[0].choose(after) is None  # position not in the book


def test_pgn_game_collection_book_weights_popular_moves(tmp_path):
    games = "".join(f'[Event "g{i}"]\n\n1. {first} e5 2. Nf3 *\n\n' for i, first in enumerate(["e4"] * 9 + ["d4"]))
    path = tmp_path / "my_games.pgn"
    path.write_text(games)
    book = discover_books(tmp_path)[0]
    assert book.kind == "games" and book.name == "my games"
    table = pgn_table(path)
    assert table[chess.polyglot.zobrist_hash(chess.Board())] == {"e2e4": 9, "d2d4": 1}
    picks = [book.choose(chess.Board(), random.Random(i)).uci() for i in range(200)]
    assert 150 < picks.count("e2e4") < 200 and "d2d4" in picks
    board = chess.Board(); board.push_uci("e2e4")
    assert book.choose(board).uci() == "e7e5"


def test_bot_uses_selected_book_and_can_skip_it(tmp_path):
    (tmp_path / "a.pgn").write_text('[Event "x"]\n\n1. b3 *\n')
    (tmp_path / "b.pgn").write_text('[Event "y"]\n\n1. g3 *\n')
    bot = SemsBot(engine=None, rng=random.Random(1))  # book moves never touch the engine
    bot.move_books = discover_books(tmp_path)
    board = chess.Board()
    assert bot.choose_move(board, BotSettings(book="b")).move.uci() == "g2g3"
    first = bot.choose_move(board, BotSettings(book="all"))
    assert first.move.uci() == "b2b3" and first.source == "book" and first.detail == "a"
    assert bot.choose_move(board, BotSettings(book="none", opening="london")).source == "repertoire"


def test_web_rejects_unknown_book_or_opening():
    from sems.web.app import _client_settings

    assert _client_settings({"settings": {"book": "none"}}).book == "none"
    with pytest.raises(ValueError, match="move book"):
        _client_settings({"settings": {"book": "does-not-exist"}})
    with pytest.raises(ValueError, match="opening"):
        _client_settings({"settings": {"opening": "does-not-exist"}})
