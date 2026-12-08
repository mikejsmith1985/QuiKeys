"""
QuiKeys — main entry point.

Startup flow:
  1. Check vault exists → first-run wizard OR unlock dialog
  2. Derive key, decrypt vault, load macros into memory
  3. Register global hotkeys + start text expander
  4. Show system tray icon with menu
  5. Session stays unlocked until: Lock, Exit, or reboot
"""

import sys
import os
import threading
import platform
import webbrowser

# Make src/ importable when running via PyInstaller or directly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk
from PIL import Image

import single_instance
import updater
import vault as vault_mod
from config import APP_NAME, APP_VERSION, VAULT_FILE
from hotkeys import HotkeyManager
from expander import Expander

try:
    import pystray
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False


# ---------------------------------------------------------------------------
# App state
# ---------------------------------------------------------------------------

class AppState:
    vault_data: dict = {}
    password: str = ""
    locked: bool = True


STATE = AppState()
_hotkey_mgr: HotkeyManager | None = None
_expander: Expander | None = None
_manager_win = None
_root: tk.Tk | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_macros() -> list:
    return STATE.vault_data.get("macros", [])


def _get_settings() -> dict:
    import vault as vault_mod
    return vault_mod.get_settings(STATE.vault_data)


def _should_open_manager_on_startup() -> bool:
    """
    Decide whether to show the Manager window right after unlocking.

    By default QuiKeys starts quietly in the tray so it stays out of the way.
    The Manager is still shown when there is no tray icon, because otherwise
    the user would have no way to reach the app.
    """
    if not HAS_TRAY:
        return True
    return bool(_get_settings().get("open_manager_on_startup", False))


def _load_icon() -> Image.Image:
    """Load icon from assets, or generate on the fly if missing."""
    icon_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "assets",
        "icon.png",
    )
    if not os.path.isfile(icon_path):
        from generate_icon import generate_icon
        return generate_icon()
    return Image.open(icon_path)


# ---------------------------------------------------------------------------
# Listener lifecycle
# ---------------------------------------------------------------------------

def _start_listeners() -> None:
    global _hotkey_mgr, _expander

    if _hotkey_mgr:
        _hotkey_mgr.stop()
    if _expander:
        _expander.stop()

    _hotkey_mgr = HotkeyManager(_get_macros, _get_settings)
    _hotkey_mgr.start()

    _expander = Expander(_get_macros, _get_settings)
    _expander.start()

    _warn_about_refused_hotkeys()


def _warn_about_refused_hotkeys() -> None:
    """
    Tell the user when Windows refused one of their hotkeys.

    Without this the key press silently reaches whichever program owns the
    combo, which looks exactly like QuiKeys pasting an old value.
    """
    if _hotkey_mgr is None:
        return
    refused_hotkeys = _hotkey_mgr.get_refused_hotkeys()
    if not refused_hotkeys:
        return
    import tkinter.messagebox as mb
    mb.showwarning(
        APP_NAME,
        "These hotkeys could not be registered because another program is "
        "already using them:\n\n  " + "\n  ".join(refused_hotkeys) +
        "\n\nPick a different hotkey, or close the other program and save again.",
    )


def _stop_listeners() -> None:
    global _hotkey_mgr, _expander
    if _hotkey_mgr:
        _hotkey_mgr.stop()
        _hotkey_mgr = None
    if _expander:
        _expander.stop()
        _expander = None


# ---------------------------------------------------------------------------
# Unlock / lock
# ---------------------------------------------------------------------------

def _do_unlock() -> bool:
    """Show unlock dialog; return True if successful."""
    from gui.unlock import run_unlock_dialog

    is_first_run = not vault_mod.vault_exists()
    result = run_unlock_dialog(parent=_root, is_first_run=is_first_run)
    if result is None:
        return False

    vault_data, password = result
    STATE.vault_data = vault_data
    STATE.password = password
    STATE.locked = False
    return True


def _do_lock(icon=None, item=None) -> None:
    """Wipe in-memory secrets and stop listeners."""
    _stop_listeners()
    STATE.vault_data = {}
    STATE.password = ""
    STATE.locked = True
    # Re-show unlock dialog (run on main thread via root.after)
    if _root:
        _root.after(0, _unlock_and_resume)


def _unlock_and_resume() -> None:
    # The Manager window holds a reference to the vault it was opened with.
    # Unlocking loads a brand-new vault object, so a kept-alive Manager would
    # save edits that the running hotkeys and triggers never see.  Discard it
    # here (on the Tk main thread) so the next open binds to the live vault.
    _discard_manager_window()
    if not _do_unlock():
        # User cancelled — offer to quit
        if _root:
            import tkinter.messagebox as mb
            if mb.askyesno("QuiKeys", "Cancel unlock? QuiKeys will exit."):
                _quit_app()
            else:
                _unlock_and_resume()
        return
    _start_listeners()


# ---------------------------------------------------------------------------
# Manager window
# ---------------------------------------------------------------------------

def _discard_manager_window() -> None:
    """Destroy the cached Manager window so it cannot edit a vault from a previous unlock."""
    global _manager_win
    if _manager_win is None:
        return
    _manager_win.win.destroy()
    _manager_win = None


def _open_manager(icon=None, item=None) -> None:
    global _manager_win
    if _root is None:
        return
    if _manager_win is None:
        from gui.manager import ManagerWindow
        _manager_win = ManagerWindow(
            _root,
            STATE.vault_data,
            STATE.password,
            on_macros_changed=_on_macros_changed,
        )
    _root.after(0, _manager_win.show)


def _on_macros_changed() -> None:
    if _hotkey_mgr:
        _hotkey_mgr.reload()
        _warn_about_refused_hotkeys()


# ---------------------------------------------------------------------------
# Update check
# ---------------------------------------------------------------------------

def _check_for_updates_from_tray(icon=None, item=None) -> None:
    """Tray menu action: check now and always tell the user the outcome."""
    _start_update_check(should_report_no_update=True)


def _start_update_check(should_report_no_update: bool) -> None:
    """Run the update check on a background thread so a slow network never freezes the app."""
    threading.Thread(
        target=_run_update_check,
        args=(should_report_no_update,),
        daemon=True,
    ).start()


def _run_update_check(should_report_no_update: bool) -> None:
    """Ask GitHub for the newest release, then show the result on the Tk main thread."""
    update_result = updater.check_for_update(APP_VERSION)
    if _root is None:
        return
    # Tk windows may only be touched from the main thread, so hand the result over.
    _root.after(0, lambda: _show_update_check_result(update_result, should_report_no_update))


def _show_update_check_result(update_result: "updater.UpdateCheckResult", should_report_no_update: bool) -> None:
    """
    Tell the user what the update check found.

    The automatic check at startup only speaks up when there is an update, so
    being offline or already current never interrupts the user. The tray
    menu's "Check for Updates" always reports back.
    """
    import tkinter.messagebox as mb

    if update_result.status == updater.STATUS_UPDATE_AVAILABLE:
        wants_download_page = mb.askyesno(
            APP_NAME,
            f"{APP_NAME} v{update_result.latest_version} is available "
            f"(you have v{APP_VERSION}).\n\nOpen the download page?",
        )
        if wants_download_page:
            webbrowser.open(update_result.download_page_url)
        return
    if not should_report_no_update:
        return
    if update_result.status == updater.STATUS_UP_TO_DATE:
        mb.showinfo(APP_NAME, f"You have the latest version of {APP_NAME} (v{APP_VERSION}).")
        return
    mb.showwarning(
        APP_NAME,
        "Could not check for updates. Check your internet connection and try again.",
    )


# ---------------------------------------------------------------------------
# Quit
# ---------------------------------------------------------------------------

def _quit_app(icon=None, item=None) -> None:
    _stop_listeners()
    if icon:
        icon.stop()
    if _root:
        _root.after(0, _root.destroy)


# ---------------------------------------------------------------------------
# System tray
# ---------------------------------------------------------------------------

def _build_tray_icon() -> "pystray.Icon":
    menu = pystray.Menu(
        pystray.MenuItem("Open Manager", _open_manager, default=True),
        pystray.MenuItem("Check for Updates", _check_for_updates_from_tray),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Lock", _do_lock),
        pystray.MenuItem("Exit", _quit_app),
    )
    icon = pystray.Icon(APP_NAME, _load_icon(), f"{APP_NAME} v{APP_VERSION}", menu)
    return icon


def _run_tray(icon: "pystray.Icon") -> None:
    icon.run()


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    global _root

    # Generate icon asset if missing
    icon_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "assets",
        "icon.png",
    )
    if not os.path.isfile(icon_path):
        try:
            from generate_icon import save_icon
            save_icon(icon_path)
        except Exception:
            pass

    # Hidden Tk root — needed for dialogs and manager window
    _root = tk.Tk()
    _root.withdraw()
    _root.title(APP_NAME)

    # A second copy would leave the first one running with the macros it
    # loaded earlier, still answering hotkeys and triggers with old values.
    if not single_instance.acquire_single_instance_lock():
        import tkinter.messagebox as mb
        mb.showinfo(
            APP_NAME,
            f"{APP_NAME} is already running.\n\n"
            "Open it from the tray icon (Open Manager), or choose Exit there "
            "before starting it again.",
        )
        _root.destroy()
        sys.exit(0)

    # Unlock (blocks until dialog closes)
    if not _do_unlock():
        _root.destroy()
        sys.exit(0)

    _start_listeners()

    if HAS_TRAY:
        tray = _build_tray_icon()
        tray_thread = threading.Thread(target=_run_tray, args=(tray,), daemon=True)
        tray_thread.start()

    if _should_open_manager_on_startup():
        _open_manager()

    # Quietly look for a newer release; the user only hears about it if there is one.
    _start_update_check(should_report_no_update=False)

    # Run Tk event loop (keeps dialogs and manager window alive)
    _root.mainloop()

    _stop_listeners()


if __name__ == "__main__":
    main()
