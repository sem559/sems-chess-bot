"""Move books in books/: Polyglot .bin files, or .pgn game collections (e.g. your own games).

A PGN collection becomes a book: for every position in the first moves of those games, the
bot plays one of the moves that was played there, weighted by how often.
"""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import chess
import chess.pgn
import chess.polyglot

BOOKS_DIR = Path(__file__).resolve().parent.parent / "books"
PGN_MAX_GAMES = 20_000  # keeps the first load of a huge export to seconds, not minutes
PGN_MAX_PLIES = 24      # only the opening phase goes into the book
KINDS = {".bin": "polyglot", ".pgn": "games"}

_pgn_cache: dict[Path, tuple[float, dict[int, Counter]]] = {}


@dataclass(frozen=True)
class MoveBook:
    id: str
    name: str
    kind: str  # "polyglot" or "games"
    path: Path

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "kind": self.kind}

    def choose(self, board: chess.Board, rng: random.Random | None = None) -> chess.Move | None:
        rng = rng or random.Random()
        if self.kind == "polyglot":
            try:
                with chess.polyglot.open_reader(self.path) as reader:
                    move = reader.weighted_choice(board, random=rng).move
            except (IndexError, OSError, ValueError):
                return None
            return move if move in board.legal_moves else None
        counts = pgn_table(self.path).get(chess.polyglot.zobrist_hash(board))
        if not counts:
            return None
        moves = [(chess.Move.from_uci(u), n) for u, n in counts.items()]
        moves = [(m, n) for m, n in moves if m in board.legal_moves]
        if not moves:
            return None
        return rng.choices([m for m, _ in moves], weights=[n for _, n in moves], k=1)[0]


def discover_books(books_dir: Path = BOOKS_DIR) -> list[MoveBook]:
    if not books_dir.is_dir():
        return []
    return [
        MoveBook(p.stem, p.stem.replace("_", " ").replace("-", " "), KINDS[p.suffix.lower()], p)
        for p in sorted(books_dir.iterdir())
        if p.is_file() and p.suffix.lower() in KINDS
    ]


def pgn_table(path: Path) -> dict[int, Counter]:
    """Position hash -> Counter of UCI moves played there. Cached until the file changes."""
    mtime = path.stat().st_mtime
    cached = _pgn_cache.get(path)
    if cached and cached[0] == mtime:
        return cached[1]
    table: dict[int, Counter] = {}
    with path.open(encoding="utf-8-sig", errors="replace") as handle:
        for _ in range(PGN_MAX_GAMES):
            game = chess.pgn.read_game(handle)
            if game is None:
                break
            if game.headers.get("FEN") or game.errors:
                continue  # only standard games from the normal start, skip broken ones
            board = game.board()
            for ply, move in enumerate(game.mainline_moves()):
                if ply >= PGN_MAX_PLIES:
                    break
                table.setdefault(chess.polyglot.zobrist_hash(board), Counter())[move.uci()] += 1
                board.push(move)
    _pgn_cache[path] = (mtime, table)
    return table
