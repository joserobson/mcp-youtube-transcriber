"""Tests for optional youtube_uploader.py (YouTube Data API v3 with mocks)."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import youtube_uploader


class TestDescriptionBuilder:
    def test_build_video_description_includes_credits_and_original_url(self):
        desc = youtube_uploader.build_video_description(
            original_title="Palestra de Arquitetura",
            channel="Canal Oficial",
            original_url="https://www.youtube.com/watch?v=xyz98765432",
        )
        assert "Palestra de Arquitetura" in desc
        assert "Canal Oficial" in desc
        assert "https://www.youtube.com/watch?v=xyz98765432" in desc
        assert "inteligência artificial" in desc.lower()


class TestUploadVideo:
    def test_rejects_public_or_invalid_privacy_status(self, tmp_path):
        video = tmp_path / "video.mp4"
        video.write_bytes(b"mp4")
        with pytest.raises(ValueError, match="private|unlisted"):
            youtube_uploader.upload_video(
                video_path=video,
                title="Resumo",
                original_title="Palestra",
                channel="Canal",
                original_url="https://youtube.com/watch?v=12345678901",
                privacy_status="public",
            )

    def test_rejects_missing_video_file(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            youtube_uploader.upload_video(
                video_path=tmp_path / "missing.mp4",
                title="Resumo",
                original_title="Palestra",
                channel="Canal",
                original_url="https://youtube.com/watch?v=12345678901",
            )

    def test_upload_video_submits_private_or_unlisted_with_credits(self, tmp_path):
        video = tmp_path / "aula.mp4"
        video.write_bytes(b"mp4-content")

        fake_request = MagicMock()
        fake_request.next_chunk.side_effect = [
            (MagicMock(progress=lambda: 0.5), None),
            (None, {"id": "yt_video_999"}),
        ]
        fake_youtube = MagicMock()
        fake_youtube.videos.return_value.insert.return_value = fake_request

        with patch.object(youtube_uploader, "_get_youtube_service", return_value=fake_youtube), \
             patch.dict(sys.modules, {"googleapiclient.http": MagicMock(MediaFileUpload=MagicMock())}):
            result = youtube_uploader.upload_video(
                video_path=video,
                title="Resumo: Palestra X",
                original_title="Palestra X",
                channel="Canal X",
                original_url="https://youtube.com/watch?v=12345678901",
                privacy_status="unlisted",
            )

        assert result["video_id"] == "yt_video_999"
        assert result["privacy_status"] == "unlisted"
        assert result["url"] == "https://www.youtube.com/watch?v=yt_video_999"

        insert_kwargs = fake_youtube.videos.return_value.insert.call_args.kwargs
        assert insert_kwargs["body"]["status"]["privacyStatus"] == "unlisted"
        assert "Palestra X" in insert_kwargs["body"]["snippet"]["description"]
        assert "Canal X" in insert_kwargs["body"]["snippet"]["description"]
        assert "https://youtube.com/watch?v=12345678901" in insert_kwargs["body"]["snippet"]["description"]
