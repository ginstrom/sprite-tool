"""The `tiled` target: a grid of equal tiles with fixed numbers, and a Tiled tileset."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from PIL import Image

from sprite_tool.manifest import json_bytes
from sprite_tool.model import ExportTarget, Sprite
from sprite_tool.render import TRANSPARENT, png_bytes
from sprite_tool.tilelock import tile_key

# The version of Tiled's JSON format that the tileset is written in.
FORMAT_VERSION = "1.10"


def export(
    sprites: Sequence[Sprite], images: Mapping[tuple[str, str], Image.Image], target: ExportTarget
) -> dict[str, bytes]:
    """`<name>.png`, `<name>.tsj` and `<name>.tiles.json`. `target.numbers` says
    where each tile goes; numbers of deleted tiles are left transparent."""
    width, height = target.tile
    columns = target.columns
    rows = max(1, -(-len(target.numbers) // columns))
    numbers = {key: number for number, key in enumerate(target.numbers) if key is not None}
    sheet = Image.new("RGBA", (columns * width, rows * height), TRANSPARENT)
    index: dict[str, object] = {}
    for sprite in sprites:
        across, down = sprite.canvas.width // width, sprite.canvas.height // height
        frames = {}
        for frame in sprite.frames:
            image = images[sprite.id, frame.name]
            grid = [[numbers[tile_key(sprite.id, frame.name, col, row)] for col in range(across)] for row in range(down)]
            for row, line in enumerate(grid):
                for col, number in enumerate(line):
                    x, y = col * width, row * height
                    tile = image.crop((x, y, x + width, y + height))
                    sheet.paste(tile, (number % columns * width, number // columns * height))
            frames[frame.name] = grid
        index[sprite.id] = {"frames": frames, "size": [across, down]}
    tileset = {
        "columns": columns,
        "image": f"{target.name}.png",
        "imageheight": sheet.height,
        "imagewidth": sheet.width,
        "margin": 0,
        "name": target.name,
        "spacing": 0,
        "tilecount": columns * rows,
        "tileheight": height,
        "tilewidth": width,
        "type": "tileset",
        "version": FORMAT_VERSION,
    }
    return {
        f"{target.name}.png": png_bytes(sheet),
        f"{target.name}.tsj": json_bytes(tileset),
        f"{target.name}.tiles.json": json_bytes({"sprites": index, "tile": [width, height]}),
    }
