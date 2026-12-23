# Tiled export

- **Date:** 2026-12-23
- **Release:** 0.9.0
- **Amends:** [sprite-tool.md](sprite-tool.md) (non-goals, 4.3, 4.6, 4.7)
- **Issue:** [#4](https://github.com/ginstrom/sprite-tool/issues/4)

## Problem

A Tiled map refers to a tile by its position in the sheet. The atlas targets
sort their sheet by height and id, so a new sprite moves the others and every
map already drawn shows the wrong tiles. They also have no way to cut a 32x32
desk into the four tiles a 16x16 map needs.

## Scope

A target that exports **tiles**. Maps stay out of scope: they are drawn in
Tiled, and the tool neither reads nor writes one.

## Behavior

`type = "tiled"` takes `out`, `name` (default `tiles`), `tile` (required),
`columns` (default 16) and the selection keys. It writes `<name>.png`,
`<name>.tsj` and `<name>.tiles.json`, through the manifest.

Tile numbers are in `<name>.tiles.lock.json`, beside `sprite-tool.toml`:

```json
{
  "tile": [16, 16],
  "tiles": ["carpet/main/0,0", null, "desk/main/0,0"],
  "version": 1
}
```

A tile's number is its place in the list. Its name is
`<id>/<frame>/<column>,<row>`.

| Case | Result |
|---|---|
| New tile | Added at the end. Several at once go in order of id, frame, row, column |
| Tile gone: sprite deleted, renamed, blank, `build = false` or not selected | `null`, and the number is not used again, even if the tile returns |
| `columns` changed | The image is laid out again; numbers stay |
| `tile` changed | Config error. Numbers mean nothing at another size; use a new `name` |
| Lock file missing, no tileset yet | Numbered from 0 |
| Lock file missing, `<name>.tsj` present | `build` exits 2; `build --check` gives E401 |
| Lock file unreadable, or a tile listed twice | Config error |
| Two `tiled` targets with one name | Config error, as they would share a lock file |
| Sprite not a whole number of tiles | E111, from `check` and `build` |

## Decisions

- **A list with nulls,** not a map of names to numbers. A number can't be
  given twice, a diff shows additions as added lines, and no separate counter
  is needed to remember numbers that are out of use.
- **The lock file is a source.** It can't be worked out again from the
  sprites, so it is kept with them and is not in a manifest, which would
  delete it along with a removed target.
- **The lock file is written before the tileset.** If the build is interrupted
  between them, the next build uses the same numbers.
