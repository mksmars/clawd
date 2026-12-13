"""Version checks against the release feed.

The pet works fully offline: if the feed is unreachable the check simply
fails silently. Only the manual menu item reports the outcome.
"""

import json
import re
import urllib.request
import webbrowser

RELEASES_URL = "https://api.github.com/repos/mksmars/clawd/releases/latest"
RELEASES_PAGE = "https://github.com/mksmars/clawd/releases"
VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def parse_version(text):
    match = VERSION_RE.search(text or "")
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def is_newer(remote, current):
    remote_version = parse_version(remote)
    current_version = parse_version(current)
    if remote_version is None or current_version is None:
        return False
    return remote_version > current_version


def fetch_latest(timeout=6):
    """Return (version, page_url) for the latest published release."""
    request = urllib.request.Request(
        RELEASES_URL,
        headers={"User-Agent": "Clawd", "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    version = str(data.get("tag_name") or "").lstrip("vV")
    url = str(data.get("html_url") or RELEASES_PAGE)
    if not version:
        raise ValueError("no tag in release feed")
    return version, url


def open_url(url):
    try:
        webbrowser.open(url)
    except OSError:
        return False
    return True
