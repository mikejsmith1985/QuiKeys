# Changelog — QuiKeys

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed
- The source version now reads 0.0.13 to match the released app. The release
  script's version bump was blocked on master, so the v0.0.13 tag points at a
  commit that still said 0.0.12 (the published zip itself reports 0.0.13).

## [0.0.13] — 2026-12-08

### Added
- **Check for updates.** At startup QuiKeys quietly asks GitHub Releases whether
  a newer version is out, and if so offers to open the download page. The tray
  menu also has **Check for Updates**, which always reports back (up to date, or
  could not reach GitHub). Nothing is downloaded or installed automatically, and
  being offline never interrupts startup.

### Changed
- **QuiKeys now starts quietly in the system tray.** After you unlock, the
  Manager window no longer pops up; open it from the tray icon. To get the old
  behaviour back, tick "Open this window when QuiKeys starts" in Settings. The
  Manager still opens on launch if no tray icon is available.

### Fixed
- **Hotkeys no longer deliver an old value after a macro is edited or deleted.**
  Each hotkey used to capture its macro's text when it was registered, so any
  registration that outlived an edit kept pasting the old text. Hotkeys now look
  up the macro's current text at the moment the key is pressed; a deleted macro
  delivers nothing and a new macro reusing the same hotkey delivers its own text.
- **Only one copy of QuiKeys can run at a time.** Closing the Manager window
  only hides it to the tray, so starting QuiKeys again used to launch a second
  copy. The first copy kept the hotkeys and text triggers it had loaded earlier
  and kept answering them with old values, while Windows silently refused the
  hotkeys to the new copy. A second launch now shows "QuiKeys is already
  running" and exits.
- **QuiKeys now warns when Windows refuses a hotkey** because another program
  already owns that key combo, instead of failing silently.

## [0.0.12] — 2026-10-12

### Fixed
- **Edited macros now take effect immediately after Lock → Unlock.**
  The Macro Manager kept a reference to the vault from the previous unlock, so
  edits made after locking were saved to disk but hotkeys and text triggers kept
  delivering the old text until QuiKeys was restarted. The Manager is now rebuilt
  on every unlock so it always edits the live vault.
- **Hotkeys can no longer go dead after saving a macro.** Reloading hotkeys now
  waits for the previous listener to release its key combos before re-registering,
  closing a race where Windows rejected the new registration silently.
- **Hotkey window creation uses correct 64-bit Win32 types**, removing an access
  violation raised inside Windows each time hotkeys were (re)registered.

### Added
- First automated test suite (`tests/`, run with `python -m pytest`) and
  `requirements-dev.txt`.

## [0.0.11] — 2026-04-09

### Fixed
- **Hotkeys now fire when a Windows Security or credential dialog has keyboard focus.**
  Switched from pynput's `WH_KEYBOARD_LL` hook (blocked by elevated/protected windows)
  to the Win32 `RegisterHotKey` API, which is intercepted at the kernel
  message-routing level before any application can consume the combo.
- **Clipboard write no longer silently fails on security dialogs.**
  `OpenClipboard` now retries up to 10 times (500 ms total) to handle the brief
  period when a credential dialog holds the clipboard lock to block injection.
- **Text-trigger expansions now paste in-place automatically.**
  In `clipboard_mode`, the expander was erasing the trigger and writing the
  expansion to the clipboard but not pasting it, leaving the field empty.
  A Ctrl+V is now sent automatically after the clipboard write.

## [0.0.10] — 2026-04-06

### Added
- Enterprise workflow initialized with Forge Terminal Workflow Architect

### Changed
- Hotkeys now **always** deliver text via clipboard (never keystroke injection).
  Press Ctrl+V after a hotkey fires to paste into any field, including Windows
  security dialogs (UAC, Windows Security, credential prompts) where `SendInput`
  is blocked by the OS. The clipboard is shared with the Windows Secure Desktop.
- `clipboard_mode` setting default changed from `false` to `true` — text-trigger
  expansions also default to clipboard delivery for all new and existing vaults
  that have not explicitly overridden the setting.
- Settings UI label updated to clarify that the `clipboard_mode` toggle now
  applies to text-trigger expansions only (hotkeys are unconditionally clipboard).

### Fixed
- Hotkeys no longer attempt keystroke injection (`SendInput`) which silently
  fails on the Windows Secure Desktop and could corrupt input in other windows.
