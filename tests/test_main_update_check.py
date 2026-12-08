"""Tests for how QuiKeys tells the user about an update check's result."""

from unittest.mock import Mock

import main
import updater

DOWNLOAD_PAGE_URL = "https://github.com/mikejsmith1985/QuiKeys/releases/tag/v0.0.13"


def _install_fake_dialogs(monkeypatch, should_accept_download: bool = True) -> dict:
    """Replace message boxes and the browser with recorders so no window opens."""
    import tkinter.messagebox as messagebox_module

    recorded_calls = {
        "askyesno": Mock(return_value=should_accept_download),
        "showinfo": Mock(),
        "showwarning": Mock(),
        "open_browser": Mock(),
    }
    monkeypatch.setattr(messagebox_module, "askyesno", recorded_calls["askyesno"], raising=False)
    monkeypatch.setattr(messagebox_module, "showinfo", recorded_calls["showinfo"], raising=False)
    monkeypatch.setattr(messagebox_module, "showwarning", recorded_calls["showwarning"], raising=False)
    monkeypatch.setattr(main.webbrowser, "open", recorded_calls["open_browser"])
    return recorded_calls


def _update_available() -> updater.UpdateCheckResult:
    return updater.UpdateCheckResult(updater.STATUS_UPDATE_AVAILABLE, "0.0.13", DOWNLOAD_PAGE_URL)


def test_available_update_opens_download_page_when_user_agrees(monkeypatch):
    recorded_calls = _install_fake_dialogs(monkeypatch, should_accept_download=True)

    main._show_update_check_result(_update_available(), should_report_no_update=False)

    recorded_calls["askyesno"].assert_called_once()
    recorded_calls["open_browser"].assert_called_once_with(DOWNLOAD_PAGE_URL)


def test_available_update_does_nothing_when_user_declines(monkeypatch):
    recorded_calls = _install_fake_dialogs(monkeypatch, should_accept_download=False)

    main._show_update_check_result(_update_available(), should_report_no_update=False)

    recorded_calls["open_browser"].assert_not_called()


def test_startup_check_stays_quiet_when_up_to_date(monkeypatch):
    recorded_calls = _install_fake_dialogs(monkeypatch)
    up_to_date = updater.UpdateCheckResult(updater.STATUS_UP_TO_DATE, "0.0.12", DOWNLOAD_PAGE_URL)

    main._show_update_check_result(up_to_date, should_report_no_update=False)

    recorded_calls["showinfo"].assert_not_called()
    recorded_calls["askyesno"].assert_not_called()


def test_startup_check_stays_quiet_when_offline(monkeypatch):
    recorded_calls = _install_fake_dialogs(monkeypatch)
    check_failed = updater.UpdateCheckResult(updater.STATUS_CHECK_FAILED)

    main._show_update_check_result(check_failed, should_report_no_update=False)

    recorded_calls["showwarning"].assert_not_called()


def test_manual_check_says_when_already_up_to_date(monkeypatch):
    recorded_calls = _install_fake_dialogs(monkeypatch)
    up_to_date = updater.UpdateCheckResult(updater.STATUS_UP_TO_DATE, "0.0.12", DOWNLOAD_PAGE_URL)

    main._show_update_check_result(up_to_date, should_report_no_update=True)

    recorded_calls["showinfo"].assert_called_once()


def test_manual_check_says_when_github_cannot_be_reached(monkeypatch):
    recorded_calls = _install_fake_dialogs(monkeypatch)
    check_failed = updater.UpdateCheckResult(updater.STATUS_CHECK_FAILED)

    main._show_update_check_result(check_failed, should_report_no_update=True)

    recorded_calls["showwarning"].assert_called_once()


def test_background_check_hands_result_to_tk_main_thread(monkeypatch):
    root_window = Mock()
    monkeypatch.setattr(main, "_root", root_window)
    monkeypatch.setattr(main.updater, "check_for_update", lambda current_version: _update_available())

    main._run_update_check(should_report_no_update=True)

    root_window.after.assert_called_once()
