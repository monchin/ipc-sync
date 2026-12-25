import hashlib
import json
from email.message import Message
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import pytest

from scripts.publish import publish

VERSION = "1.2.3"
WHEEL = f"ipc_sync-{VERSION}-py3-none-any.whl"
SDIST = f"ipc_sync-{VERSION}.tar.gz"


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    for name in (WHEEL, SDIST):
        (tmp_path / name).write_text(name)
    return tmp_path


def release(*filenames: str) -> BytesIO:
    files = [
        {"filename": name, "digests": {"sha256": hashlib.sha256(name.encode()).hexdigest()}}
        for name in filenames
    ]
    return BytesIO(json.dumps({"urls": files}).encode())


@pytest.mark.parametrize("existing", [(), (WHEEL,), (SDIST,), (WHEEL, SDIST)])
def test_publish_missing_files_only(dist: Path, existing: tuple[str, ...]) -> None:
    uploads = []

    def upload(command: list[str], *, check: bool) -> None:
        assert check and command[:-1] == ["pdm", "publish", "--no-build", "--dest"]
        uploads.append({file.name: file.read_text() for file in Path(command[-1]).iterdir()})

    with patch("scripts.publish.urlopen") as get, patch("scripts.publish.subprocess.run", upload):
        if existing:
            get.return_value = release(*existing)
        else:
            get.side_effect = HTTPError("", 404, "Not Found", Message(), None)
        publish(dist, VERSION)
        get.assert_called_once_with(f"https://pypi.org/pypi/ipc-sync/{VERSION}/json", timeout=30)

    missing = {name: name for name in (WHEEL, SDIST) if name not in existing}
    assert uploads == ([missing] if missing else [])


def test_hash_mismatch_stops_before_any_upload(dist: Path) -> None:
    (dist / SDIST).write_text("different")
    with (
        patch("scripts.publish.urlopen", return_value=release(SDIST)),
        patch("scripts.publish.subprocess.run") as run,
        pytest.raises(ValueError, match="different file"),
    ):
        publish(dist, VERSION)
    run.assert_not_called()


def test_failed_lookup_does_not_publish(dist: Path) -> None:
    error = HTTPError("", 503, "Unavailable", Message(), None)
    with (
        patch("scripts.publish.urlopen", side_effect=error),
        patch("scripts.publish.subprocess.run") as run,
        pytest.raises(HTTPError),
    ):
        publish(dist, VERSION)
    run.assert_not_called()


def test_unexpected_artifact_is_rejected(dist: Path) -> None:
    (dist / "extra.whl").touch()
    with (
        patch("scripts.publish.urlopen") as get,
        pytest.raises(ValueError, match="Expected exactly"),
    ):
        publish(dist, VERSION)
    get.assert_not_called()
