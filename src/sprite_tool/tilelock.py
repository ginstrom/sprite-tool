"""The lock file of a `tiled` target: which tile has which number.

A map refers to a tile by its number, so a number never changes hands. The
file lists the tiles in number order; a deleted tile leaves null in its place.
It is a source, kept beside `sprite-tool.toml` and committed, so it is not in
any output directory's manifest.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from .manifest import json_bytes
from .model import ExportTarget, Problem, Sprite
from .project import ConfigError

VERSION = 1

# A tile's name in number order; None is the number of a deleted tile.
Numbers = tuple[str | None, ...]


def tile_key(sprite_id: str, frame: str, col: int, row: int) -> str:
    """`desk/main/1,0`: the second tile of the top row of the desk's frame `main`."""
    return f"{sprite_id}/{frame}/{col},{row}"


def tile_keys(sprites: Sequence[Sprite], tile: tuple[int, int]) -> list[str]:
    """Every tile of `sprites`, by sprite id, then frame in file order, then row and column."""
    return [
        tile_key(sprite.id, frame.name, col, row)
        for sprite in sorted(sprites, key=lambda sprite: sprite.id)
        for frame in sprite.frames
        for row in range(sprite.canvas.height // tile[1])
        for col in range(sprite.canvas.width // tile[0])
    ]


def assign(old: Numbers, keys: Sequence[str]) -> Numbers:
    """`old` with the tiles not in `keys` emptied and the new ones added at the end."""
    current, known = set(keys), set(old)
    return tuple(key if key in current else None for key in old) + tuple(key for key in keys if key not in known)


def read(target: ExportTarget) -> Numbers | None:
    """The numbers in the target's lock file; None when there is no file."""
    path = target.lock
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise ConfigError(f"{path}: cannot read tile numbers ({exc})") from None
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise ConfigError(f"{path}: not a version {VERSION} tile lock file")
    tiles = data.get("tiles")
    if not isinstance(tiles, list) or not all(key is None or isinstance(key, str) for key in tiles):
        raise ConfigError(f"{path}: tiles must be a list of tile names and nulls")
    seen: set[str] = set()
    for key in tiles:
        if key in seen:
            raise ConfigError(f"{path}: tile {key!r} is listed twice")
        if key is not None:
            seen.add(key)
    if data.get("tile") != list(target.tile):
        raise ConfigError(
            f"{path}: numbers tiles of size {data.get('tile')}, not {list(target.tile)};"
            " to change the tile size, give the target a new name"
        )
    return tuple(tiles)


def content(target: ExportTarget, numbers: Numbers) -> bytes:
    return json_bytes({"tile": list(target.tile), "tiles": list(numbers), "version": VERSION})


def compare(target: ExportTarget, numbers: Numbers) -> list[Problem]:
    """An E401 when the lock file is not what a build would write. Changes nothing."""
    path = target.lock
    if not path.is_file():
        state = "missing"
    elif path.read_bytes() != content(target, numbers):
        state = "stale"
    else:
        return []
    return [Problem(path=path, line=0, col=0, code="E401", message=state)]


def check_not_lost(target: ExportTarget) -> None:
    """Raise `ConfigError` when the lock file is gone but its tileset is not:
    numbering afresh could change the tiles of maps already drawn."""
    tileset = target.out / f"{target.name}.tsj"
    if not target.lock.is_file() and tileset.exists():
        raise ConfigError(
            f"{target.lock} is missing, and {tileset} was built with it; restore it from version control,"
            " or delete the tileset to number its tiles afresh"
        )


def write(target: ExportTarget, numbers: Numbers) -> None:
    data = content(target, numbers)
    if not target.lock.is_file() or target.lock.read_bytes() != data:
        target.lock.write_bytes(data)
