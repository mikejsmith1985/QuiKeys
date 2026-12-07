"""Tests that a hotkey always delivers the macro text that is saved right now, never an older value."""

from unittest.mock import Mock

import hotkeys

REUSED_HOTKEY = "ctrl+shift+1"


def _capture_delivered_texts(monkeypatch) -> list:
    """Replace clipboard delivery with a recorder and run handlers synchronously."""
    delivered_texts = []
    monkeypatch.setattr(hotkeys, "_do_deliver", lambda text, get_settings: delivered_texts.append(text))

    class _RunImmediately:
        def __init__(self, target, args=(), daemon=None, **_ignored):
            self._target = target
            self._args = args

        def start(self):
            self._target(*self._args)

    monkeypatch.setattr(hotkeys.threading, "Thread", _RunImmediately)
    return delivered_texts


def _build_handler_for(macros: list):
    """Build the hotkey map the way the listener does and return the handler for REUSED_HOTKEY."""
    hotkey_manager = hotkeys.HotkeyManager(lambda: macros)
    return hotkey_manager._build_raw_mapping()[REUSED_HOTKEY]


def test_edited_text_is_delivered_even_if_listener_was_not_reloaded(monkeypatch):
    delivered_texts = _capture_delivered_texts(monkeypatch)
    macros = [{"id": "pw", "text": "OldPassword", "hotkey": REUSED_HOTKEY}]
    registered_handler = _build_handler_for(macros)

    macros[0] = {"id": "pw", "text": "NewPassword", "hotkey": REUSED_HOTKEY}
    registered_handler()

    assert delivered_texts == ["NewPassword"]


def test_deleted_macro_delivers_nothing_from_a_leftover_handler(monkeypatch):
    delivered_texts = _capture_delivered_texts(monkeypatch)
    macros = [{"id": "pw", "text": "OldPassword", "hotkey": REUSED_HOTKEY}]
    registered_handler = _build_handler_for(macros)

    macros.clear()
    registered_handler()

    assert delivered_texts == []


def test_new_macro_reusing_a_deleted_hotkey_delivers_the_new_text(monkeypatch):
    delivered_texts = _capture_delivered_texts(monkeypatch)
    macros = [{"id": "old", "text": "OldPassword", "hotkey": REUSED_HOTKEY}]
    registered_handler = _build_handler_for(macros)

    macros.clear()
    macros.append({"id": "new", "text": "BrandNewValue", "hotkey": REUSED_HOTKEY})
    registered_handler()

    assert delivered_texts == ["BrandNewValue"]


def test_hotkey_matching_ignores_case_and_spacing(monkeypatch):
    delivered_texts = _capture_delivered_texts(monkeypatch)
    macros = [{"id": "pw", "text": "Value", "hotkey": "Ctrl + Shift + 1"}]
    hotkey_manager = hotkeys.HotkeyManager(lambda: macros)

    hotkey_manager._build_raw_mapping()["Ctrl + Shift + 1"]()

    assert delivered_texts == ["Value"]


def test_win32_listener_reports_hotkeys_windows_refused():
    listener = hotkeys._Win32HotkeyListener({"ctrl+shift+1": Mock(), "ctrl+shift+2": Mock()})
    fake_user32 = Mock()
    # Windows refuses the first combo (another program holds it) and accepts the second.
    fake_user32.RegisterHotKey.side_effect = [0, 1]

    listener._register_all_hotkeys(fake_user32, window_handle=1)

    assert listener.refused_hotkeys == ["ctrl+shift+1"]
    assert list(listener._registered_handlers) == [1]


def test_manager_exposes_refused_hotkeys_from_its_listener():
    hotkey_manager = hotkeys.HotkeyManager(lambda: [])
    hotkey_manager._listener = Mock(refused_hotkeys=["ctrl+shift+3"])

    assert hotkey_manager.get_refused_hotkeys() == ["ctrl+shift+3"]


def test_manager_without_listener_reports_no_refused_hotkeys():
    assert hotkeys.HotkeyManager(lambda: []).get_refused_hotkeys() == []
