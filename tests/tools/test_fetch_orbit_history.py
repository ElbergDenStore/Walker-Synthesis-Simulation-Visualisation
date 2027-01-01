"""The download of a few files out of a large archive, without the network."""

import io
import zipfile

from tools.fetch_orbit_history import FileOverHttp, fetch_series


class Answer(io.BytesIO):
    def __init__(self, content: bytes, size: int) -> None:
        super().__init__(content)
        self.headers = {"Content-Range": f"bytes 0-0/{size}"}


def test_only_the_element_sets_are_read_from_the_archive(tmp_path, monkeypatch):
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as file:
        file.writestr("data/ephemeris/large.csv", b"x" * 3_000_000)
        file.writestr("data/TLE/full_data/2024-05-01_2024-05-02_space_track_data.csv", "one")
        file.writestr("data/TLE/full_data/2024-05-02_2024-05-03_space_track_data.csv", "two")
        file.writestr("__MACOSX/data/TLE/full_data/2024-05-02.csv", "not wanted")
    content = archive.getvalue()
    num_bytes_sent = 0

    def answer(self: FileOverHttp, byte_range: str) -> Answer:
        nonlocal num_bytes_sent
        first, last = (int(number) for number in byte_range.removeprefix("bytes=").split("-"))
        num_bytes_sent += last + 1 - first
        return Answer(content[first : last + 1], len(content))

    monkeypatch.setattr(FileOverHttp, "_open", answer)
    monkeypatch.setattr("tools.fetch_orbit_history.BLOCK_BYTES", 1000)
    fetch_series(tmp_path)
    found = {path.name: path.read_text() for path in (tmp_path / "series").iterdir()}
    assert found == {
        "full_data_2024-05-01_2024-05-02_space_track_data.csv": "one",
        "full_data_2024-05-02_2024-05-03_space_track_data.csv": "two",
    }
    assert num_bytes_sent < 100_000
