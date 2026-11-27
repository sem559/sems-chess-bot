"""Opening repertoires: the built-in lines plus your own files in openings/ (PGN or JSON)."""
from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from pathlib import Path

import chess
import chess.pgn

DATA = Path(__file__).resolve().parent / "data" / "openings.json"
USER_DIR = Path(__file__).resolve().parent.parent / "openings"
SIDES = ("white", "black", "any")
MAX_LINE_PLIES = 60

_MOVE_NUMBER = re.compile(r"^\d+\.+")
_RESULTS = {"1-0", "0-1", "1/2-1/2", "*"}


@dataclass(frozen=True)
class Opening:
    id: str
    name: str
    eco: str
    side: str  # "white" / "black": whose opening this is; "any": usable with either color
    lines: tuple[tuple[str, ...], ...]  # UCI moves from the starting position
    source: str = "built-in"  # or the user file it came from

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "eco": self.eco, "side": self.side, "source": self.source}

    def plays_as(self, color: chess.Color) -> bool:
        return self.side == "any" or self.side == ("white" if color == chess.WHITE else "black")


def parse_line(text: str) -> tuple[str, ...]:
    """'1. e4 c5 2. Nf3' (SAN), 'e2e4 c7c5' (UCI) or a mix -> UCI moves. Raises ValueError."""
    board = chess.Board()
    out = []
    for raw in text.split():
        token = _MOVE_NUMBER.sub("", raw).strip()
        if not token or token in _RESULTS:
            continue
        try:
            move = board.parse_san(token)
        except ValueError:
            try:
                move = chess.Move.from_uci(token)
            except ValueError:
                move = None
            if move is None or move not in board.legal_moves:
                raise ValueError(f"illegal or unknown move '{raw}' at ply {len(out) + 1}") from None
        out.append(move.uci())
        board.push(move)
    if not out:
        raise ValueError("line has no moves")
    return tuple(out[:MAX_LINE_PLIES])


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "opening"


def _side(value: str | None, where: str, problems: list[str]) -> str:
    side = (value or "any").strip().lower()
    if side not in SIDES:
        problems.append(f"{where}: side must be white, black or any (got '{value}'); using 'any'")
        return "any"
    return side


def _pgn_lines(node: chess.pgn.GameNode, prefix: tuple[str, ...] = ()):
    """Every path from the start to the end of a variation, as UCI tuples."""
    if not node.variations:
        if prefix:
            yield prefix[:MAX_LINE_PLIES]
        return
    for child in node.variations:
        yield from _pgn_lines(child, prefix + (child.move.uci(),))


def _load_user_json(path: Path, problems: list[str]) -> list[dict]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        problems.append(f"{path.name}: can't read JSON ({exc})")
        return []
    entries = raw if isinstance(raw, list) else [raw]
    found = []
    for i, entry in enumerate(entries, 1):
        where = f"{path.name} #{i}"
        if not isinstance(entry, dict) or not entry.get("name") or not isinstance(entry.get("lines"), list):
            problems.append(f"{where}: needs a \"name\" and a list of \"lines\"")
            continue
        lines = []
        for n, text in enumerate(entry["lines"], 1):
            try:
                lines.append(parse_line(str(text)))
            except ValueError as exc:
                problems.append(f"{where} ({entry['name']}), line {n}: {exc}")
        if lines:
            found.append({"id": entry.get("id"), "name": str(entry["name"]), "eco": str(entry.get("eco", "")),
                          "side": _side(entry.get("side"), where, problems), "lines": lines})
    return found


def _load_user_pgn(path: Path, problems: list[str]) -> list[dict]:
    found = []
    try:
        handle = path.open(encoding="utf-8-sig", errors="replace")
    except OSError as exc:
        problems.append(f"{path.name}: can't read ({exc})")
        return []
    with handle:
        i = 0
        while (game := chess.pgn.read_game(handle)) is not None:
            i += 1
            where = f"{path.name} game {i}"
            if game.errors:
                problems.append(f"{where}: {game.errors[0]}")
                continue
            if game.headers.get("FEN") or game.headers.get("SetUp") == "1":
                problems.append(f"{where}: lines must start from the normal starting position")
                continue
            lines = list(dict.fromkeys(_pgn_lines(game)))
            if not lines:
                problems.append(f"{where}: no moves")
                continue
            name = next((game.headers.get(h) for h in ("Opening", "Event")
                         if game.headers.get(h) not in (None, "", "?")), f"{path.stem} {i}")
            found.append({"id": None, "name": name, "eco": game.headers.get("ECO", ""),
                          "side": _side(game.headers.get("Side"), where, problems), "lines": lines})
    return found


class OpeningBook:
    def __init__(self, openings: list[Opening], problems: list[str] | None = None):
        self.openings = {o.id: o for o in openings}
        self.problems = problems or []

    @classmethod
    def load(cls, path: Path = DATA) -> "OpeningBook":
        """The built-in repertoire only."""
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls([
            Opening(o["id"], o["name"], o["eco"], o["side"], tuple(tuple(l.split()) for l in o["lines"]))
            for o in raw
        ])

    @classmethod
    def load_all(cls, user_dir: Path = USER_DIR) -> "OpeningBook":
        """Built-in openings plus every .pgn/.json in `user_dir`. Bad files are reported in
        `.problems` instead of raising, so one typo never stops the bot."""
        book = cls.load()
        problems: list[str] = []
        files = sorted(p for p in user_dir.glob("*") if p.suffix.lower() in (".pgn", ".json")) if user_dir.is_dir() else []
        for path in files:
            loader = _load_user_pgn if path.suffix.lower() == ".pgn" else _load_user_json
            for entry in loader(path, problems):
                base = "my-" + _slug(entry["id"] or entry["name"])
                oid, n = base, 2
                while oid in book.openings:
                    oid, n = f"{base}-{n}", n + 1
                book.openings[oid] = Opening(oid, entry["name"], entry["eco"], entry["side"],
                                             tuple(entry["lines"]), source=path.name)
        book.problems = problems
        return book

    def get(self, opening_id: str) -> Opening:
        return self.openings[opening_id]

    def next_move(self, board: chess.Board, opening_id: str, rng: random.Random | None = None) -> chess.Move | None:
        """Next repertoire move if the game so far is a prefix of one of the opening's lines."""
        opening = self.openings.get(opening_id)
        if opening is None or board.root() != chess.Board():
            return None
        played = tuple(m.uci() for m in board.move_stack)
        options = {
            line[len(played)]
            for line in opening.lines
            if len(line) > len(played) and line[: len(played)] == played
        }
        legal = [chess.Move.from_uci(u) for u in sorted(options) if chess.Move.from_uci(u) in board.legal_moves]
        if not legal:
            return None
        return (rng or random).choice(legal)
