"""The app data folder moved from ~/.panda-agent to ~/.causly-analyst; nothing may be lost."""
from pathlib import Path

import pytest

from desktop_runtime import main
from desktop_runtime.app_paths import ENV_OVERRIDE, resolve_app_data_dir


def make_legacy(home: Path) -> Path:
    legacy = home / ".panda-agent"
    (legacy / "data").mkdir(parents=True)
    (legacy / "settings.db").write_bytes(b"providers and keys")
    (legacy / "data" / "orders.csv").write_text("id\n1\n")
    return legacy


def test_fresh_install_creates_the_new_folder(tmp_path):
    path = resolve_app_data_dir(tmp_path)

    assert path == tmp_path / ".causly-analyst"
    assert path.is_dir()
    assert not (tmp_path / ".panda-agent").exists()


def test_legacy_folder_is_moved_with_all_its_contents(tmp_path):
    legacy = make_legacy(tmp_path)

    path = resolve_app_data_dir(tmp_path)

    assert path == tmp_path / ".causly-analyst"
    assert (path / "settings.db").read_bytes() == b"providers and keys"
    assert (path / "data" / "orders.csv").read_text() == "id\n1\n"
    assert not legacy.exists()


def test_migration_runs_only_once(tmp_path):
    make_legacy(tmp_path)
    resolve_app_data_dir(tmp_path)
    (tmp_path / ".causly-analyst" / "settings.db").write_bytes(b"changed after migration")

    again = resolve_app_data_dir(tmp_path)

    assert (again / "settings.db").read_bytes() == b"changed after migration"


def test_existing_new_folder_wins_and_legacy_is_left_alone(tmp_path):
    legacy = make_legacy(tmp_path)
    new = tmp_path / ".causly-analyst"
    new.mkdir()
    (new / "settings.db").write_bytes(b"new")

    path = resolve_app_data_dir(tmp_path)

    assert (path / "settings.db").read_bytes() == b"new"
    assert (legacy / "settings.db").read_bytes() == b"providers and keys"


def test_saved_data_folder_inside_the_legacy_folder_is_rebased(tmp_path):
    legacy = make_legacy(tmp_path)
    (legacy / "data_dir.txt").write_text(str(legacy / "data"), encoding="utf-8")

    path = resolve_app_data_dir(tmp_path)

    assert Path((path / "data_dir.txt").read_text(encoding="utf-8")) == path / "data"
    assert (path / "data").is_dir()


def test_saved_data_folder_elsewhere_is_untouched(tmp_path):
    legacy = make_legacy(tmp_path)
    elsewhere = tmp_path / "my-reports"
    (legacy / "data_dir.txt").write_text(str(elsewhere), encoding="utf-8")

    path = resolve_app_data_dir(tmp_path)

    assert (path / "data_dir.txt").read_text(encoding="utf-8") == str(elsewhere)


def test_failed_move_keeps_using_the_old_folder_and_loses_nothing(tmp_path, monkeypatch):
    legacy = make_legacy(tmp_path)

    def locked(self, target):
        raise PermissionError("in use by another process")

    monkeypatch.setattr(Path, "rename", locked)

    path = resolve_app_data_dir(tmp_path)

    assert path == legacy
    assert (legacy / "settings.db").read_bytes() == b"providers and keys"
    assert not (tmp_path / ".causly-analyst").exists()


def test_env_override_wins_when_no_base_is_given(tmp_path, monkeypatch):
    target = tmp_path / "portable"
    monkeypatch.setenv(ENV_OVERRIDE, str(target))

    assert resolve_app_data_dir() == target
    assert target.is_dir()


# -- the chosen data folder -----------------------------------------------------


@pytest.fixture()
def isolated_app_dir(tmp_path, monkeypatch):
    monkeypatch.delenv("CAUSLY_DATA_DIR", raising=False)
    monkeypatch.setattr(main, "APP_DATA_DIR", tmp_path)
    monkeypatch.setattr(main, "DATA_DIR_FILE", tmp_path / "data_dir.txt")
    return tmp_path


def test_saved_data_folder_is_used_when_it_exists(isolated_app_dir):
    chosen = isolated_app_dir / "reports"
    chosen.mkdir()
    (isolated_app_dir / "data_dir.txt").write_text(str(chosen), encoding="utf-8")

    assert main.load_data_folder() == chosen


def test_missing_saved_data_folder_falls_back_to_the_default(isolated_app_dir):
    (isolated_app_dir / "data_dir.txt").write_text(str(isolated_app_dir / "gone"), encoding="utf-8")

    assert main.load_data_folder() == isolated_app_dir / "data"
    assert (isolated_app_dir / "data").is_dir()
