"""Tests that QuiKeys starts quietly in the tray unless the user asks for the Manager on launch."""

from unittest.mock import Mock

import main
import vault
from gui.manager import ManagerWindow


def test_new_vaults_default_to_starting_in_the_tray():
    assert vault.get_settings({})["open_manager_on_startup"] is False


def test_manager_stays_hidden_on_launch_when_tray_is_available(monkeypatch):
    monkeypatch.setattr(main, "HAS_TRAY", True)
    monkeypatch.setattr(main, "_get_settings", lambda: {"open_manager_on_startup": False})

    assert main._should_open_manager_on_startup() is False


def test_manager_opens_on_launch_when_user_turned_it_on(monkeypatch):
    monkeypatch.setattr(main, "HAS_TRAY", True)
    monkeypatch.setattr(main, "_get_settings", lambda: {"open_manager_on_startup": True})

    assert main._should_open_manager_on_startup() is True


def test_manager_always_opens_when_there_is_no_tray_icon(monkeypatch):
    # Without a tray icon the user would have no way to reach the app at all.
    monkeypatch.setattr(main, "HAS_TRAY", False)
    monkeypatch.setattr(main, "_get_settings", lambda: {"open_manager_on_startup": False})

    assert main._should_open_manager_on_startup() is True


def test_saving_clipboard_settings_keeps_the_startup_choice(monkeypatch):
    saved_vault = {"macros": [], "settings": {"open_manager_on_startup": True}}
    manager_window = ManagerWindow.__new__(ManagerWindow)
    manager_window._vault = saved_vault
    manager_window._password = "pw"
    manager_window._clipboard_var = Mock(get=lambda: False)
    manager_window._clear_delay_var = Mock(get=lambda: 10.0)
    monkeypatch.setattr(vault, "save_vault", Mock())

    manager_window._save_settings()

    assert saved_vault["settings"]["open_manager_on_startup"] is True
    assert saved_vault["settings"]["clipboard_mode"] is False
