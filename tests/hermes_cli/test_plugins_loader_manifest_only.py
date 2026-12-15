"""The Python plugin loader accepts a manifest-only desktop package that ``hermes plugins validate``
admits: ``plugin.yaml`` + ``desktop/plugin.js`` and no ``__init__.py`` is a complete package and must
not record a failed load or emit the ``No __init__.py`` WARNING on every scan. A directory whose
``__init__.py`` is broken still warns, and a manifest with nothing loadable beside it still warns.
"""

import logging
from pathlib import Path

import hermes_yaml as yaml

from hermes_cli.plugins import PluginManager


def _make_user_plugin(tmp_path, monkeypatch, name: str, files: dict[str, str]) -> Path:
    home = tmp_path / "hermes_home"
    plugin_dir = home / "plugins" / name
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.yaml").write_text(
        yaml.safe_dump({"name": name, "version": "0.1.0"}), encoding="utf-8")
    for rel, body in files.items():
        path = plugin_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    (home / "config.yaml").write_text(
        yaml.safe_dump({"plugins": {"enabled": [name]}}), encoding="utf-8")
    monkeypatch.setenv("HERMES_HOME", str(home))
    return plugin_dir


def _load_user_plugin(tmp_path, monkeypatch, caplog, name: str, files: dict[str, str]):
    _make_user_plugin(tmp_path, monkeypatch, name, files)
    manager = PluginManager()
    with caplog.at_level(logging.WARNING, logger="hermes_cli.plugins"):
        manager.discover_and_load()
    return manager._plugins[name]


def test_manifest_only_desktop_package_loads_without_warning(tmp_path, monkeypatch, caplog):
    loaded = _load_user_plugin(
        tmp_path, monkeypatch, caplog, "gizmo",
        {"desktop/plugin.js": "export default { id: 'gizmo' }\n"},
    )

    assert loaded.enabled
    assert not loaded.load_failed
    assert loaded.error is None
    assert "No __init__.py" not in caplog.text
    assert "Failed to load plugin 'gizmo'" not in caplog.text


def test_broken_python_plugin_still_warns(tmp_path, monkeypatch, caplog):
    loaded = _load_user_plugin(
        tmp_path, monkeypatch, caplog, "broken",
        {"__init__.py": "raise RuntimeError('boom')\n",
         "desktop/plugin.js": "export default {}\n"},
    )

    assert loaded.load_failed
    assert "Failed to load plugin 'broken'" in caplog.text


def test_manifest_with_nothing_loadable_still_warns(tmp_path, monkeypatch, caplog):
    loaded = _load_user_plugin(tmp_path, monkeypatch, caplog, "empty", {})

    assert loaded.load_failed
    assert "No __init__.py" in caplog.text
