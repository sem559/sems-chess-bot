# Your move books

A move book tells the bot what to play in positions it "knows", and is used after its opening line ends.
Put books here, then pick one under **Move book** in the game (choose **Custom** as opponent). By default
the bot uses **all** of them, and **No book** turns them off.

Files you add here stay on your computer. They're ignored by git.

## Polyglot books (`.bin`)

The standard opening-book format used by most chess engines and GUIs. There are many free ones online.
The bot picks moves weighted by the book's own weights.

## Game collections (`.pgn`)

Any PGN file full of games becomes a book. For each position in the first **12 moves** (24 plies) of
those games, the bot plays one of the moves that was actually played there, picking popular moves more often.

Fun ideas:
- **Your own games:** export them from Lichess (profile → *Export games*) or chess.com, and the bot plays your openings.
- **A friend's games:** play against their repertoire.
- **A famous player's games:** most master collections are freely available as PGN.

Up to 20,000 games per file are read. Very big files take a few seconds the first time they're used.

## Which book wins?

1. The bot's **opening** line (if one is chosen) comes first.
2. Then the **move book(s)**: with *All my books*, the first one (alphabetically) that knows the position is used.
3. Then **Stockfish** takes over.

Personalities can use a book too. Add `"book": "<file name without extension>"` to one in
`sems/data/personalities.json`, or set `book:` for a time control in `sems/lichess/config.yaml`.
