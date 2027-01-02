"""A caption says what is in its own picture, which the file beside the picture tells."""

import json
from pathlib import Path

import pytest

from walkersim.web.job_folder import pictures_of


def caption_of(folder: Path, name: str, drawn: dict[str, object]) -> str:
    """Return the caption of a picture that was drawn in this way."""
    (folder / "result").mkdir(exist_ok=True)
    (folder / f"result/{name}.png").touch()
    (folder / f"result/{name}.json").write_text(json.dumps({"config": drawn}), encoding="utf-8")
    (picture,) = pictures_of(folder, 0)
    return picture.caption


@pytest.mark.parametrize(("ring", "said"), [("The gap", "purple circle"), ("", "picture")])
def test_a_purple_circle_is_named_only_where_there_is_one(tmp_path: Path, ring: str, said: str) -> None:
    """The picture that explains a design of one's own has none, and its caption spoke of it."""
    caption = caption_of(tmp_path, "Gap", {"view": {"mark_center": ring}})
    assert f"which is in the middle of the {said}." in caption
    assert ("circle" in caption) == bool(ring)


def test_the_orbits_that_are_left_out_are_counted(tmp_path: Path) -> None:
    def drawn(num_orbits: int, num_planes: int) -> dict[str, object]:
        constellation = {"constellation": {"num_planes": num_planes}}
        return {"num_orbits_drawn": num_orbits, "simulation": constellation}

    assert "drawn" not in caption_of(tmp_path, "Globe", drawn(9, 9))
    said = caption_of(tmp_path, "Globe", drawn(24, 241))
    assert said.endswith("Only 24 of the 241 orbits are drawn, so that the Earth can be seen.")


def test_a_picture_of_an_older_version_still_has_its_caption(tmp_path: Path) -> None:
    assert caption_of(tmp_path, "Globe", {}).endswith("the edge of a footprint.")
