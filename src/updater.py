"""Checks GitHub Releases for a newer QuiKeys version so users learn when an update is out."""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable

from config import APP_NAME, UPDATE_CHECK_TIMEOUT_SECONDS, UPDATE_RELEASES_API_URL

# ── Result statuses ──────────────────────────────────────────────────

STATUS_UPDATE_AVAILABLE = "update_available"
STATUS_UP_TO_DATE = "up_to_date"
STATUS_CHECK_FAILED = "check_failed"

# GitHub asks API clients to identify themselves and request its JSON format.
GITHUB_REQUEST_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": f"{APP_NAME}-update-check",
}

# Versions look like "0.0.12"; release tags add a leading "v".
VERSION_PART_COUNT = 3


@dataclass
class UpdateCheckResult:
    """What an update check found: its status, the newest version, and where to download it."""

    status: str
    latest_version: str = ""
    download_page_url: str = ""


# ── Version comparison ───────────────────────────────────────────────

def parse_version(version_text: str) -> tuple[int, ...] | None:
    """Turn "v0.0.13" or "0.0.13" into (0, 0, 13); return None when it is not a version."""
    version_parts = version_text.strip().lstrip("vV").split(".")
    if len(version_parts) != VERSION_PART_COUNT:
        return None
    if not all(version_part.isdigit() for version_part in version_parts):
        return None
    return tuple(int(version_part) for version_part in version_parts)


def is_newer_version(candidate_version: str, current_version: str) -> bool:
    """Return True only when candidate_version is a readable version later than current_version."""
    candidate_parts = parse_version(candidate_version)
    current_parts = parse_version(current_version)
    if candidate_parts is None or current_parts is None:
        return False
    # Compare as numbers so 0.0.10 counts as newer than 0.0.9.
    return candidate_parts > current_parts


# ── GitHub lookup ────────────────────────────────────────────────────

def fetch_latest_release() -> dict:
    """Ask GitHub for the newest published (non-draft, non-prerelease) QuiKeys release."""
    release_request = urllib.request.Request(UPDATE_RELEASES_API_URL, headers=GITHUB_REQUEST_HEADERS)
    with urllib.request.urlopen(release_request, timeout=UPDATE_CHECK_TIMEOUT_SECONDS) as release_response:
        return json.load(release_response)


def check_for_update(
    current_version: str,
    fetch_latest_release: Callable[[], dict] = fetch_latest_release,
) -> UpdateCheckResult:
    """
    Compare this copy's version with the newest GitHub release.

    Never raises: being offline or GitHub being unavailable must not stop
    QuiKeys from running, so any problem is reported as STATUS_CHECK_FAILED.
    """
    try:
        latest_release = fetch_latest_release()
    except (urllib.error.URLError, OSError, ValueError):
        return UpdateCheckResult(STATUS_CHECK_FAILED)

    latest_tag = str(latest_release.get("tag_name", ""))
    if parse_version(latest_tag) is None:
        return UpdateCheckResult(STATUS_CHECK_FAILED)

    latest_version = latest_tag.lstrip("vV")
    download_page_url = str(latest_release.get("html_url", ""))
    if is_newer_version(latest_version, current_version):
        return UpdateCheckResult(STATUS_UPDATE_AVAILABLE, latest_version, download_page_url)
    return UpdateCheckResult(STATUS_UP_TO_DATE, latest_version, download_page_url)
