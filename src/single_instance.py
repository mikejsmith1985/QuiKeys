"""
Single-instance guard — makes sure only one copy of QuiKeys runs per user session.

Why this exists: closing the Manager window only hides it (QuiKeys keeps
running in the tray).  If the user then launches QuiKeys again, a second copy
starts.  The first copy still holds the global hotkeys and still watches for
text triggers using the macros it loaded earlier, so it keeps pasting old
values even after the macro is edited or deleted in the new copy.  Windows
also silently refuses to give the new copy a hotkey the old copy holds.
Refusing to start a second copy removes that whole class of stale-value bugs.

The lock is released automatically by the operating system when the process
exits, even if it crashes, so a stale lock can never block a fresh start.
"""

import os
import platform

import config

# Name of the Windows mutex.  "Local\" scopes it to the signed-in user's session.
WINDOWS_MUTEX_NAME = "Local\\QuiKeys-SingleInstance"

# Windows error code returned when a named mutex already exists.
ERROR_ALREADY_EXISTS = 183

# Lock file used on macOS / Linux, kept next to the vault.
LOCK_FILE_PATH = os.path.join(config.VAULT_DIR, "quikeys.lock")

# The mutex handle or open lock file; kept alive for the life of the process.
_held_lock = None


def acquire_single_instance_lock() -> bool:
    """
    Claim the single-instance lock.

    Returns True when this is the only running copy of QuiKeys (or this
    process already holds the lock), and False when another copy is running.
    """
    global _held_lock
    if _held_lock is not None:
        return True
    if platform.system() == "Windows":
        _held_lock = _acquire_windows_mutex()
    else:
        _held_lock = _acquire_lock_file()
    return _held_lock is not None


def release_single_instance_lock() -> None:
    """Give up the lock early (normally the OS releases it on exit)."""
    global _held_lock
    if _held_lock is None:
        return
    if hasattr(_held_lock, "close"):
        _held_lock.close()
    else:
        import ctypes
        ctypes.windll.kernel32.CloseHandle(_held_lock)
    _held_lock = None


# ── Platform helpers ────────────────────────────────────────────────────────

def _acquire_windows_mutex():
    """Create the named mutex; return its handle, or None if another copy owns it."""
    import ctypes
    import ctypes.wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = [ctypes.wintypes.LPVOID, ctypes.wintypes.BOOL, ctypes.wintypes.LPCWSTR]
    kernel32.CloseHandle.argtypes = [ctypes.wintypes.HANDLE]

    mutex_handle = kernel32.CreateMutexW(None, False, WINDOWS_MUTEX_NAME)
    is_owned_by_another_copy = ctypes.get_last_error() == ERROR_ALREADY_EXISTS
    if not mutex_handle:
        # Could not create the mutex at all; do not block the user from starting.
        return None if is_owned_by_another_copy else _UNGUARDED
    if is_owned_by_another_copy:
        kernel32.CloseHandle(mutex_handle)
        return None
    return mutex_handle


def _acquire_lock_file():
    """Take an exclusive lock on the lock file; return the open file, or None if another copy holds it."""
    import fcntl

    os.makedirs(os.path.dirname(LOCK_FILE_PATH), exist_ok=True)
    lock_file = open(LOCK_FILE_PATH, "a+")
    try:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock_file.close()
        return None
    return lock_file


class _UnguardedLock:
    """Placeholder lock used when the OS gave no mutex; lets the app start rather than fail closed."""

    def close(self) -> None:
        return None


_UNGUARDED = _UnguardedLock()
