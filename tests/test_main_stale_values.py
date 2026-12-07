"""Tests that QuiKeys refuses a second copy and warns when another program holds a hotkey."""

from unittest.mock import Mock

import pytest

import main


def test_second_copy_exits_before_unlocking(monkeypatch):
    monkeypatch.setattr(main.tk, "Tk", Mock())
    monkeypatch.setattr(main.single_instance, "acquire_single_instance_lock", lambda: False)
    show_info = Mock()
    monkeypatch.setattr("tkinter.messagebox.showinfo", show_info)
    unlock = Mock()
    monkeypatch.setattr(main, "_do_unlock", unlock)

    with pytest.raises(SystemExit):
        main.main()

    show_info.assert_called_once()
    unlock.assert_not_called()


def test_refused_hotkeys_are_reported_to_the_user(monkeypatch):
    monkeypatch.setattr(main, "_hotkey_mgr", Mock(get_refused_hotkeys=lambda: ["ctrl+shift+1"]))
    show_warning = Mock()
    monkeypatch.setattr("tkinter.messagebox.showwarning", show_warning)

    main._on_macros_changed()

    show_warning.assert_called_once()
    assert "ctrl+shift+1" in show_warning.call_args.args[1]


def test_no_warning_when_every_hotkey_registered(monkeypatch):
    monkeypatch.setattr(main, "_hotkey_mgr", Mock(get_refused_hotkeys=lambda: []))
    show_warning = Mock()
    monkeypatch.setattr("tkinter.messagebox.showwarning", show_warning)

    main._on_macros_changed()

    show_warning.assert_not_called()
