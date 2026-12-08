"""Tests for the update check that compares this copy of QuiKeys with the newest GitHub release."""

import urllib.error

import updater


def _fake_release(tag_name: str) -> dict:
    """Build the parts of a GitHub "latest release" answer that the update check reads."""
    return {
        "tag_name": tag_name,
        "html_url": f"https://github.com/mikejsmith1985/QuiKeys/releases/tag/{tag_name}",
        "draft": False,
        "prerelease": False,
    }


# ── Version parsing ──────────────────────────────────────────────────

def test_parse_version_reads_tag_with_leading_v():
    assert updater.parse_version("v0.0.13") == (0, 0, 13)


def test_parse_version_reads_plain_version():
    assert updater.parse_version("1.2.3") == (1, 2, 3)


def test_parse_version_rejects_unreadable_text():
    assert updater.parse_version("nightly") is None


def test_newer_patch_is_detected():
    assert updater.is_newer_version("0.0.13", "0.0.12") is True


def test_versions_compare_as_numbers_not_text():
    # As text "0.0.9" sorts after "0.0.10"; as a version it is older.
    assert updater.is_newer_version("0.0.10", "0.0.9") is True


def test_same_or_older_version_is_not_newer():
    assert updater.is_newer_version("0.0.12", "0.0.12") is False
    assert updater.is_newer_version("0.0.11", "0.0.12") is False


def test_unreadable_version_is_never_newer():
    assert updater.is_newer_version("nightly", "0.0.12") is False


# ── Checking for updates ─────────────────────────────────────────────

def test_check_reports_newer_release_with_its_download_page():
    update_result = updater.check_for_update("0.0.12", fetch_latest_release=lambda: _fake_release("v0.0.13"))

    assert update_result.status == updater.STATUS_UPDATE_AVAILABLE
    assert update_result.latest_version == "0.0.13"
    assert update_result.download_page_url == "https://github.com/mikejsmith1985/QuiKeys/releases/tag/v0.0.13"


def test_check_reports_up_to_date_when_latest_release_matches():
    update_result = updater.check_for_update("0.0.12", fetch_latest_release=lambda: _fake_release("v0.0.12"))

    assert update_result.status == updater.STATUS_UP_TO_DATE


def test_check_reports_failure_when_github_cannot_be_reached():
    def raise_network_error():
        raise urllib.error.URLError("offline")

    update_result = updater.check_for_update("0.0.12", fetch_latest_release=raise_network_error)

    assert update_result.status == updater.STATUS_CHECK_FAILED


def test_check_reports_failure_when_release_has_no_readable_version():
    update_result = updater.check_for_update("0.0.12", fetch_latest_release=lambda: {"html_url": "x"})

    assert update_result.status == updater.STATUS_CHECK_FAILED
