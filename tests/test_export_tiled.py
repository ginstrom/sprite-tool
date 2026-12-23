"""The `tiled` target: a tile grid whose numbers never change hands."""

import json

import pytest
from conftest import write_project
from PIL import Image

from sprite_tool.cli import main
from sprite_tool.model import ExportTarget
from sprite_tool.tilelock import assign

CONFIG = """\
version = 1

[canvas.tile]
size = [2, 2]
anchor = [0, 0]

[canvas.prop]
size = [4, 2]
anchor = [0, 0]

[canvas.odd]
size = [3, 2]
anchor = [0, 0]

[[export]]
type = "tiled"
out = "out"
name = "office"
tile = [2, 2]
columns = 3
"""
PALETTE = '[colors]\nk = "#000000"\nw = "#ffffff"\nr = "#ff0000"\ng = "#00ff00"\n'
COLOURS = {"k": (0, 0, 0, 255), "w": (255, 255, 255, 255), "r": (255, 0, 0, 255), "g": (0, 255, 0, 255)}


@pytest.fixture
def root(tmp_path):
    root = write_project(tmp_path / "art", CONFIG, PALETTE)
    tile(root, "carpet", "g")
    tile(root, "wall", "w")
    return root


def tile(root, name, key):
    (root / f"{name}.sprite.toml").write_text(f'canvas = "tile"\n[frames]\nmain = """\n{key * 2}\n{key * 2}\n"""\n')


def desk(root, canvas="prop", rows=("kkrr", "kkrr"), extra=""):
    grid = "\n".join(rows)
    (root / "desk.sprite.toml").write_text(f'canvas = "{canvas}"\n[frames]\nmain = """\n{grid}\n"""\n{extra}')


def build(root, *flags):
    return main(["build", *flags, "--project", str(root)])


def lock(root):
    return json.loads((root / "office.tiles.lock.json").read_text())["tiles"]


def index(root):
    return json.loads((root / "out" / "office.tiles.json").read_text())["sprites"]


def colour_at(root, number):
    """The one colour of tile `number`, found as Tiled finds it: from the tileset."""
    tileset = json.loads((root / "out" / "office.tsj").read_text())
    assert (tileset["margin"], tileset["spacing"]) == (0, 0)
    w, h, columns = tileset["tilewidth"], tileset["tileheight"], tileset["columns"]
    x, y = number % columns * w, number // columns * h
    with Image.open(root / "out" / tileset["image"]) as sheet:
        assert sheet.size == (tileset["imagewidth"], tileset["imageheight"])
        assert tileset["tilecount"] == sheet.width // w * (sheet.height // h)
        ((_, colour),) = sheet.convert("RGBA").crop((x, y, x + w, y + h)).getcolors()
    return colour


def test_a_sprite_larger_than_a_tile_is_cut_up_in_every_frame(root):
    desk(root, extra='[frames.lit]\nfrom = "main"\nflip = true\n')
    assert build(root) == 0

    assert index(root)["desk"] == {"frames": {"main": [[1, 2]], "lit": [[3, 4]]}, "size": [2, 1]}
    assert [colour_at(root, n) for n in range(6)] == [COLOURS[k] for k in "gkrrkw"]


def test_a_new_sprite_goes_at_the_end_and_moves_nothing(root):
    assert build(root) == 0
    assert lock(root) == ["carpet/main/0,0", "wall/main/0,0"]

    desk(root)
    assert build(root) == 0
    assert lock(root) == ["carpet/main/0,0", "wall/main/0,0", "desk/main/0,0", "desk/main/1,0"]
    assert [colour_at(root, n) for n in range(4)] == [COLOURS[k] for k in "gwkr"]


def test_a_deleted_tiles_number_stays_empty_and_is_not_reused(root):
    assert build(root) == 0
    carpet = (root / "carpet.sprite.toml").read_text()
    (root / "carpet.sprite.toml").rename(root / "rug.sprite.toml")
    assert build(root) == 0

    assert lock(root) == [None, "wall/main/0,0", "rug/main/0,0"]
    assert [colour_at(root, n)[3] for n in range(3)] == [0, 255, 255]

    (root / "carpet.sprite.toml").write_text(carpet)
    assert build(root) == 0
    assert lock(root) == [None, "wall/main/0,0", "rug/main/0,0", "carpet/main/0,0"]


def test_deleting_the_last_tile_does_not_free_its_number(root):
    assert build(root) == 0
    (root / "wall.sprite.toml").unlink()
    assert build(root) == 0
    tile(root, "door", "r")
    assert build(root) == 0
    assert lock(root) == ["carpet/main/0,0", None, "door/main/0,0"]


def test_changing_columns_leaves_the_numbers_alone(root):
    desk(root)
    assert build(root) == 0
    before, numbers = [colour_at(root, n) for n in range(4)], lock(root)

    config = root / "sprite-tool.toml"
    config.write_text(config.read_text().replace("columns = 3", "columns = 2"))
    assert build(root) == 0
    assert lock(root) == numbers
    assert [colour_at(root, n) for n in range(4)] == before


@pytest.mark.parametrize("command", ["check", "build"])
def test_a_sprite_that_is_not_a_whole_number_of_tiles_is_an_error(root, capsys, command):
    desk(root, canvas="odd", rows=("kkr", "kkr"))
    assert main([command, "--project", str(root)]) == 1
    assert "E111 sprite 'desk' is 3x2, not a whole number of 2x2 tiles for export 1 (tiled)" in capsys.readouterr().out
    assert not (root / "out").exists()


def test_a_sprite_the_target_does_not_take_may_be_any_size(root):
    config = root / "sprite-tool.toml"
    config.write_text(config.read_text() + 'canvases = ["tile"]\n[[export]]\ntype = "frames"\nout = "frames"\n')
    desk(root, canvas="odd", rows=("kkr", "kkr"))
    assert build(root) == 0
    assert sorted(index(root)) == ["carpet", "wall"]


def test_check_reports_a_missing_or_stale_lock_file_and_writes_nothing(root, capsys):
    path = root / "office.tiles.lock.json"
    assert build(root, "--check") == 1
    assert "office.tiles.lock.json: E401 missing" in capsys.readouterr().out
    assert not path.exists() and not (root / "out").exists()

    assert build(root) == 0
    assert build(root, "--check") == 0
    before = path.read_bytes()
    tile(root, "door", "r")
    capsys.readouterr()
    assert build(root, "--check") == 1
    assert "office.tiles.lock.json: E401 stale" in capsys.readouterr().out
    assert path.read_bytes() == before


def test_a_lost_lock_file_stops_the_build(root, capsys):
    assert build(root) == 0
    (root / "office.tiles.lock.json").unlink()
    sheet = (root / "out" / "office.png").read_bytes()
    tile(root, "aaa", "r")

    assert build(root) == 2
    assert "restore it from version control" in capsys.readouterr().err
    assert not (root / "office.tiles.lock.json").exists()
    assert (root / "out" / "office.png").read_bytes() == sheet


def test_a_build_that_stops_on_an_unowned_file_leaves_the_numbers_alone(root):
    (root / "out").mkdir()
    (root / "out" / "office.png").write_bytes(b"mine")
    assert build(root) == 2
    assert not (root / "office.tiles.lock.json").exists()


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("<<<<<<< HEAD", "cannot read tile numbers"),
        ('{"version": 2}', "not a version 1 tile lock file"),
        ('{"version": 1, "tile": [2, 2], "tiles": [3]}', "a list of tile names and nulls"),
        ('{"version": 1, "tile": [2, 2], "tiles": ["a", null, null, "a"]}', "tile 'a' is listed twice"),
        ('{"version": 1, "tile": [4, 4], "tiles": []}', "numbers tiles of size [4, 4], not [2, 2]"),
    ],
)
def test_a_bad_lock_file_is_a_config_error(root, capsys, text, message):
    (root / "office.tiles.lock.json").write_text(text)
    assert build(root) == 2
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("tile = [2, 2]\n", "", "tile is required"),
        ("tile = [2, 2]", "tile = [0, 2]", "tile must be two positive integers"),
        ("columns = 3", "columns = 0", "columns must be an integer of 1 or more"),
        ("columns = 3", "padding = 1", "padding is not used by type 'tiled'"),
        ('"office"', '"../office"', "name must be a file name"),
        ("columns = 3", '[[export]]\ntype = "tiled"\nout = "b"\nname = "office"\ntile = [2, 2]', "another tiled target"),
    ],
)
def test_bad_config(root, capsys, old, new, message):
    config = root / "sprite-tool.toml"
    config.write_text(config.read_text().replace(old, new))
    assert build(root) == 2
    assert message in capsys.readouterr().err


def test_tile_and_columns_belong_to_the_tiled_target_only(root, capsys):
    config = root / "sprite-tool.toml"
    config.write_text(config.read_text().replace('type = "tiled"', 'type = "phaser"'))
    assert build(root) == 2
    assert "tile is not used by type 'phaser'" in capsys.readouterr().err


def test_no_sprites_makes_an_empty_tileset(root):
    for path in root.glob("*.sprite.toml"):
        path.unlink()
    assert build(root) == 0
    assert (lock(root), index(root)) == ([], {})


def test_guide_says_what_the_target_writes_and_to_commit_the_lock_file(root, capsys):
    assert main(["guide", "--project", str(root)]) == 0
    text = " ".join(capsys.readouterr().out.split())
    assert "office.tsj (a Tiled tileset)" in text
    assert "commit office.tiles.lock.json, never edit it" in text


def test_assign():
    assert assign((), ["b", "a"]) == ("b", "a")
    assert assign(("a", None, "b"), ["b", "c"]) == (None, None, "b", "c")
    assert ExportTarget("tiled", None, "x", None, 0).numbers == ()
