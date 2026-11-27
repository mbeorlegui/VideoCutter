"""Unit tests for fast network/offline detection and friendly YouTube URL error mapping."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest

from videocutter.application.ports import VideoDownloadError
from videocutter.infrastructure.ytdlp_downloader import (
    YtDlpDownloader,
    classify_download_error,
    is_malformed_youtube_video_url,
)


def test_classify_offline_getaddrinfo_error():
    raw = (
        "ERROR: [youtube] sqQWZozFR8k: Unable to download API page: "
        "[Errno 11001] getaddrinfo failed (caused by TransportError('[Errno 11001] getaddrinfo failed'))"
    )
    assert classify_download_error(raw, had_progress=False) == "NO_INTERNET"
    assert classify_download_error(raw, had_progress=True) == "CONNECTION_LOST"


def test_classify_mid_download_connection_drop():
    raw = "ERROR: ConnectionResetError(10054, 'An existing connection was forcibly closed')"
    assert classify_download_error(raw, had_progress=True) == "CONNECTION_LOST"


def test_classify_unavailable_and_unsupported_url():
    assert (
        classify_download_error(
            "ERROR: Unsupported URL: https://www.youtube.com/watch?v=sqQWZozFR8&feature=youtu.be"
        )
        == "VIDEO_UNAVAILABLE"
    )
    assert (
        classify_download_error("ERROR: [youtube] abc12345678: Video unavailable")
        == "VIDEO_UNAVAILABLE"
    )
    assert (
        classify_download_error("ERROR: [youtube] abc12345678: Private video")
        == "VIDEO_UNAVAILABLE"
    )


def test_malformed_youtube_video_id_detection():
    # Truncated 10-char YouTube ID (valid IDs are always 11 chars)
    assert is_malformed_youtube_video_url("https://www.youtube.com/watch?v=sqQWZozFR8")
    assert is_malformed_youtube_video_url("https://youtu.be/sqQWZozFR8")
    assert is_malformed_youtube_video_url("https://www.youtube.com/watch")

    # Valid 11-char YouTube IDs
    assert not is_malformed_youtube_video_url("https://www.youtube.com/watch?v=sqQWZozFR8k")
    assert not is_malformed_youtube_video_url("https://youtu.be/sqQWZozFR8k")
    assert not is_malformed_youtube_video_url("https://www.youtube.com/shorts/sqQWZozFR8k")

    # Non-YouTube direct URLs are untouched
    assert not is_malformed_youtube_video_url("https://example.com/match.mp4")


def test_downloader_fails_fast_when_offline(tmp_path: Path, monkeypatch):
    def _fail_dns(*_args, **_kwargs):
        raise socket.gaierror(11001, "getaddrinfo failed")

    monkeypatch.setattr(socket, "getaddrinfo", _fail_dns)

    downloader = YtDlpDownloader()
    with pytest.raises(VideoDownloadError) as exc_info:
        downloader.download("https://youtu.be/sqQWZozFR8k", tmp_path)

    assert exc_info.value.error_code == "NO_INTERNET"


def test_downloader_fails_fast_on_truncated_youtube_id(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_a, **_kw: [])

    downloader = YtDlpDownloader()
    with pytest.raises(VideoDownloadError) as exc_info:
        downloader.download("https://www.youtube.com/watch?v=sqQWZozFR8", tmp_path)

    assert exc_info.value.error_code == "VIDEO_UNAVAILABLE"
