"""The event viewer finds the mapping tables and run-list configs without a settings.yml (a fresh clone): its
built-in defaults must point at the folders that exist in the repo, as the common paths module does."""
import os

import pytest

from event_viewer import _paths as viewer_paths
from siwecal_common import paths as common_paths


@pytest.fixture
def no_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("SIWECAL_SETTINGS", str(tmp_path / "absent_settings.yml"))
    viewer_paths.reload()
    common_paths.reload()
    yield
    monkeypatch.delenv("SIWECAL_SETTINGS")
    viewer_paths.reload()
    common_paths.reload()


def test_viewer_defaults_exist_without_settings(no_settings):
    assert os.path.isfile(os.path.join(viewer_paths.geometry_dir(), "slab_z_positions.yml"))
    assert os.path.isdir(viewer_paths.configs_dir())


def test_viewer_defaults_match_common(no_settings):
    assert viewer_paths.geometry_dir() == common_paths.geometry_dir()
    assert viewer_paths.configs_dir() == common_paths.configs_dir()
