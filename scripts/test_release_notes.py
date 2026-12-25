import pytest

from scripts.release_notes import changelog_section


def test_only_the_exact_version_and_its_subheadings_are_included() -> None:
    entry = "## [1.2.3] - 2026-01-01\n### Added\n- New feature\n\n### Fixed\n- Bug fix"
    changelog = f"# CHANGELOG\n## [1.2.30]\n- Later\n\n{entry}\n\n## [1.2.2]\n- Earlier"
    assert changelog_section(changelog, "1.2.3") == entry


def test_last_section_without_a_trailing_newline() -> None:
    entry = "## [0.1.0.post1]\n- Updated packaging"
    assert changelog_section(f"# CHANGELOG\n{entry}", "0.1.0.post1") == entry


@pytest.mark.parametrize(
    "changelog",
    [
        "## [1x2x3]\n- Different version",
        "## [1.2.3] - 2026-01-01\n\n## [1.2.2]\n- Earlier",
        "## [1.2.3]\n- First\n## [1.2.3]\n- Second",
    ],
)
def test_missing_empty_or_duplicate_section_stops_release(changelog: str) -> None:
    with pytest.raises(ValueError, match=r"CHANGELOG.md section for \[1\.2\.3\]"):
        changelog_section(changelog, "1.2.3")
