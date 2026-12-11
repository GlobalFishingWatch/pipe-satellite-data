import pytest

from pipe_satellite_data.credentials import load_space_track_password


def test_reads_the_password_from_the_file(tmp_path):
    secret = tmp_path / "password"
    secret.write_text("from-file\n")

    assert load_space_track_password(str(secret), None) == "from-file"


def test_the_file_takes_precedence_over_the_variable(tmp_path, monkeypatch):
    secret = tmp_path / "password"
    secret.write_text("from-file")
    monkeypatch.setenv("PASSWORD", "from-env")

    assert load_space_track_password(str(secret), "PASSWORD") == "from-file"


def test_falls_back_to_the_variable_if_the_file_does_not_exist(tmp_path, monkeypatch):
    monkeypatch.setenv("PASSWORD", " from-env ")

    assert load_space_track_password(str(tmp_path / "missing"), "PASSWORD") == "from-env"


def test_fails_if_the_file_is_empty(tmp_path):
    secret = tmp_path / "password"
    secret.write_text("\n")

    with pytest.raises(ValueError, match="is empty"):
        load_space_track_password(str(secret), None)


def test_fails_if_the_variable_is_not_set(monkeypatch):
    monkeypatch.delenv("PASSWORD", raising=False)

    with pytest.raises(ValueError, match="'PASSWORD' is not set"):
        load_space_track_password(None, "PASSWORD")


def test_fails_if_there_is_no_source():
    with pytest.raises(ValueError, match="No source"):
        load_space_track_password(None, None)
