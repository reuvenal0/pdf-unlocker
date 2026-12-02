"""Tests for isolated test-runner filesystem behavior."""


def test_temporary_working_directory_fixture(
    temporary_working_directory,
) -> None:
    marker = temporary_working_directory / "test-marker.txt"
    marker.write_text("temporary", encoding="utf-8")

    assert marker.read_text(encoding="utf-8") == "temporary"
