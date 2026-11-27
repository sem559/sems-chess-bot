# Your openings

Put your own opening repertoires here as **`.pgn`** or **`.json`** files. They appear under
**"Your openings"** in the game's *Bot's opening* list (pick **Custom** as opponent). New or changed
files are picked up when you start a new game or switch back to the browser tab; no restart needed.

The bot plays the next move of your line for as long as the game follows it. When its opponent leaves
the line, Stockfish takes over.

Files you add here stay on your computer. They're ignored by git, except this README and `example.pgn`.

## PGN (easiest)

Export a study or game from Lichess, chess.com, ChessBase, or any chess app, or write one by hand.
Every **variation** becomes another branch the bot can play, so one game can hold a whole repertoire:

```pgn
[Event "My Jobava London"]
[Side "white"]
[ECO "D00"]

1. d4 d5 (1... Nf6 2. Nc3 d5 3. Bf4) 2. Nc3 Nf6 3. Bf4 e6 4. e3 *
```

| Header | Meaning |
|---|---|
| `Event` or `Opening` | The name shown in the list |
| `Side` | `white`, `black` or `any`: which color the bot plays this as (default `any`) |
| `ECO` | Optional opening code |

A file can hold many games. Each one becomes a separate opening.

## JSON

```json
[
  {
    "name": "My Caro-Kann",
    "side": "black",
    "eco": "B12",
    "lines": [
      "1. e4 c6 2. d4 d5 3. e5 Bf5",
      "1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Bf5"
    ]
  }
]
```

Moves can be written normally (`Nf3`, `O-O`), with or without move numbers, or in UCI (`g1f3`).

## Problems?

If a line contains an illegal move, the game shows a **⚠ problem** note under the opening list, telling you
which file, line and move. Every other line still loads. You can also check from the terminal:

```bash
python scripts/check_books.py
```
