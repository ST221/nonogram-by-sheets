# Nonogram by Sheets

[![make.fun · u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa](https://make.fun/badge/u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa/ST221/nonogram-by-sheets/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa/ST221/nonogram-by-sheets/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-nonogram-rescue-fastest-solver-79f816aa)

An exact solver for nonograms with some cells already revealed, in one Python 3.13 file with only the standard library.

## Run

`main.py` reads the one `/input/<id>.in` and writes the solved grid to `/output/<id>.out`: `#` for filled, `.` for empty.

## How it works

- **The grid is two integers**: the cells that may still be filled and the cells that may still be empty, 32 bits a line.
- **All rows are settled at once.** The first blocks of every row slide together, then the second blocks, and so on. Adding the empty-cell mask to a set of positions makes the carry run through each gap, so one addition finds every place the next block can start. A second pass from the other end keeps the placements that let the line finish.
- **Rows become columns** through a 32 by 32 bit transpose, five masked swaps.
- **When line logic stalls**, every open cell of a line is tried both ways in one more integer, one copy of the line per try. The search branches on the cell where both answers settle many others: p and q of them, with 1/p + 1/q the least.
- **The search is compiled only when needed.** Python compiles the source on every run, and a grid that line logic finishes never needs the search, so it waits as text in `main.py`.
- **Ending.** Once the answer file is written and closed, the program ends with `os._exit(0)`, which skips the interpreter's own tidying up.

## Tests

Checked against listings of every arrangement of random lines, against a second solver on random grids from 1 by 1 to 25 by 25, and against a plain table-based reference on generated puzzles like the published description.

MIT license.
