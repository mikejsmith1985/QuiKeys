"""Tests that only one QuiKeys can run at a time, so a forgotten copy cannot keep serving old macro values."""

import platform

import pytest

import single_instance


@pytest.fixture(autouse=True)
def _isolated_lock_file(tmp_path, monkeypatch):
    """Point the lock at a temporary folder and release it after each test."""
    monkeypatch.setattr(single_instance, "LOCK_FILE_PATH", str(tmp_path / "quikeys.lock"))
    yield
    single_instance.release_single_instance_lock()


@pytest.mark.skipif(platform.system() == "Windows", reason="Windows uses a named mutex instead of a lock file")
def test_second_copy_is_refused_while_first_is_running():
    assert single_instance.acquire_single_instance_lock() is True

    held_by_first_copy = single_instance._held_lock
    single_instance._held_lock = None  # pretend to be a separate, fresh process
    try:
        assert single_instance.acquire_single_instance_lock() is False
    finally:
        single_instance._held_lock = held_by_first_copy


@pytest.mark.skipif(platform.system() == "Windows", reason="Windows uses a named mutex instead of a lock file")
def test_lock_can_be_taken_again_after_release():
    assert single_instance.acquire_single_instance_lock() is True
    single_instance.release_single_instance_lock()

    assert single_instance.acquire_single_instance_lock() is True


def test_acquiring_twice_in_the_same_process_is_allowed():
    assert single_instance.acquire_single_instance_lock() is True
    assert single_instance.acquire_single_instance_lock() is True
