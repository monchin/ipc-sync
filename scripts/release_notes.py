"""Extract the tagged version's release notes before uploading to PyPI."""

import re
import sys
from pathlib import Path


def changelog_section(changelog: str, version: str) -> str:
    sections = re.split(r"(?m)(?=^## )", changelog)
    matches = [section.strip() for section in sections if section.startswith(f"## [{version}]")]
    if len(matches) != 1:
        raise ValueError(f"Expected one CHANGELOG.md section for [{version}], found {len(matches)}")
    if not matches[0].partition("\n")[2].strip():
        raise ValueError(f"Empty CHANGELOG.md section for [{version}]")
    return matches[0]


if __name__ == "__main__":
    print(changelog_section(Path("CHANGELOG.md").read_text(encoding="utf-8"), sys.argv[1]))
