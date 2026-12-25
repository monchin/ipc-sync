"""Upload only missing files from a tested ipc-sync distribution pair."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import urlopen


def published_hashes(version: str) -> dict[str, str]:
    url = f"https://pypi.org/pypi/ipc-sync/{quote(version, safe='')}/json"
    try:
        with urlopen(url, timeout=30) as response:
            files = json.load(response)["urls"]
    except HTTPError as error:
        if error.code == 404:
            return {}
        raise
    return {file["filename"]: file["digests"]["sha256"] for file in files}


def publish(dist: Path, version: str) -> None:
    wheel = dist / f"ipc_sync-{version}-py3-none-any.whl"
    sdist = dist / f"ipc_sync-{version}.tar.gz"
    if set(dist.iterdir()) != {wheel, sdist}:
        raise ValueError(f"Expected exactly {wheel.name} and {sdist.name}")

    existing = published_hashes(version)
    with tempfile.TemporaryDirectory() as directory:
        pending = Path(directory)
        for path in (wheel, sdist):
            if path.name not in existing:
                shutil.copyfile(path, pending / path.name)
            elif hashlib.sha256(path.read_bytes()).hexdigest() != existing[path.name]:
                raise ValueError(f"PyPI already has a different file named {path.name}")
            else:
                print(f"Already published with matching SHA-256: {path.name}")

        if any(pending.iterdir()):
            subprocess.run(["pdm", "publish", "--no-build", "--dest", directory], check=True)


if __name__ == "__main__":
    publish(Path("dist"), os.environ["GITHUB_REF_NAME"].removeprefix("v"))
