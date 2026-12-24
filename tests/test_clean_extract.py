"""Tests for clean transcript extraction (no timestamps) and video metadata."""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ytmp3


SAMPLE_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


class TestVttCleaning:
    def test_clean_vtt_removes_headers_timestamps_tags_and_duplicates(self):
        raw_vtt = (
            "WEBVTT\n"
            "Kind: captions\n"
            "Language: pt\n\n"
            "00:00:01.000 --> 00:00:03.000 align:start position:0%\n"
            "<c>Olá</c> pessoal\n\n"
            "00:00:03.000 --> 00:00:05.000\n"
            "Olá pessoal\n"
            "bem-vindos à palestra\n\n"
            "00:00:05.000 --> 00:00:07.000\n"
            "bem-vindos à palestra\n"
            "sobre Python.\n"
        )
        cleaned = ytmp3._clean_vtt_text(raw_vtt)
        assert cleaned == "Olá pessoal bem-vindos à palestra sobre Python."
        assert "WEBVTT" not in cleaned
        assert "-->" not in cleaned
        assert "<c>" not in cleaned


class TestVideoMetadata:
    def test_get_video_metadata_returns_title_channel_and_url(self):
        fake_json = json.dumps({
            "title": "Arquitetura Limpa na Prática",
            "channel": "Canal Tech",
            "uploader": "Canal Tech Uploader",
            "webpage_url": SAMPLE_URL,
        })
        fake_proc = MagicMock(stdout=fake_json.encode("utf-8"), stderr=b"", returncode=0)

        with patch.object(ytmp3, "_run", return_value=fake_proc) as mock_run:
            meta = ytmp3.get_video_metadata(SAMPLE_URL)

        mock_run.assert_called_once()
        assert meta == {
            "title": "Arquitetura Limpa na Prática",
            "channel": "Canal Tech",
            "url": SAMPLE_URL,
        }


class TestCleanTranscriptExtraction:
    def test_prefers_youtube_transcript_api_when_available(self):
        fake_meta = {
            "title": "Palestra Teste",
            "channel": "Canal Teste",
            "url": SAMPLE_URL,
        }
        fake_api_instance = MagicMock()
        fake_api_instance.fetch.return_value = [
            MagicMock(text="Primeira frase."),
            MagicMock(text="Segunda frase."),
        ]
        fake_ytt_cls = MagicMock(return_value=fake_api_instance)
        fake_ytt_mod = MagicMock(YouTubeTranscriptApi=fake_ytt_cls)

        with patch.object(ytmp3, "get_video_metadata_oembed", return_value=None), \
             patch.object(ytmp3, "get_video_metadata", return_value=fake_meta), \
             patch.dict(sys.modules, {"youtube_transcript_api": fake_ytt_mod}):
            result = ytmp3.extract_clean_transcript(SAMPLE_URL, language="pt")

        assert result["title"] == "Palestra Teste"
        assert result["channel"] == "Canal Teste"
        assert result["url"] == SAMPLE_URL
        assert result["text"] == "Primeira frase. Segunda frase."
        assert result["source"] == "youtube_transcript_api"

    def test_falls_back_to_yt_dlp_subtitles_when_transcript_api_fails(self, tmp_path):
        fake_meta = {
            "title": "Palestra VTT",
            "channel": "Canal VTT",
            "url": SAMPLE_URL,
        }
        fake_ytt_cls = MagicMock()
        fake_ytt_cls.return_value.fetch.side_effect = RuntimeError("No transcript")
        fake_ytt_mod = MagicMock(YouTubeTranscriptApi=fake_ytt_cls)

        def fake_download_subs(url, tmp_dir, language):
            vtt_path = Path(tmp_dir) / "subs.pt.vtt"
            vtt_path.write_text(
                "WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nTexto via yt-dlp.\n",
                encoding="utf-8",
            )
            return vtt_path

        with patch.object(ytmp3, "get_video_metadata", return_value=fake_meta), \
             patch.dict(sys.modules, {"youtube_transcript_api": fake_ytt_mod}), \
             patch.object(ytmp3, "_download_subtitles_vtt", side_effect=fake_download_subs):
            result = ytmp3.extract_clean_transcript(SAMPLE_URL, language="pt")

        assert result["source"] == "yt_dlp_subtitles"
        assert result["text"] == "Texto via yt-dlp."

    def test_falls_back_to_whisper_when_no_subtitles_available(self, tmp_path):
        fake_meta = {
            "title": "Palestra Whisper",
            "channel": "Canal Whisper",
            "url": SAMPLE_URL,
        }
        fake_mp3 = tmp_path / "audio.mp3"
        fake_mp3.write_bytes(b"mp3")

        fake_ytt_cls = MagicMock()
        fake_ytt_cls.return_value.fetch.side_effect = RuntimeError("No transcript")
        fake_ytt_mod = MagicMock(YouTubeTranscriptApi=fake_ytt_cls)

        fake_whisper_model = MagicMock()
        fake_whisper_model.transcribe.return_value = {"text": " Texto via Whisper sem timestamps. "}
        fake_whisper = MagicMock()
        fake_whisper.load_model.return_value = fake_whisper_model

        with patch.object(ytmp3, "get_video_metadata", return_value=fake_meta), \
             patch.dict(sys.modules, {"youtube_transcript_api": fake_ytt_mod, "whisper": fake_whisper}), \
             patch.object(ytmp3, "_download_subtitles_vtt", return_value=None), \
             patch.object(ytmp3, "_resolve_mp3_source", return_value=str(fake_mp3)):
            result = ytmp3.extract_clean_transcript(SAMPLE_URL, language="pt", model="tiny")

        assert result["source"] == "whisper"
        assert result["title"] == "Palestra Whisper"
        assert result["channel"] == "Canal Whisper"
        assert result["url"] == SAMPLE_URL
        assert result["text"] == "Texto via Whisper sem timestamps."

    def test_fast_path_uses_oembed_without_calling_yt_dlp_when_captions_exist(self):
        fake_api_instance = MagicMock()
        fake_api_instance.fetch.return_value = [MagicMock(text="Fast path caption.")]
        fake_ytt_cls = MagicMock(return_value=fake_api_instance)
        fake_ytt_mod = MagicMock(YouTubeTranscriptApi=fake_ytt_cls)

        oembed_meta = {
            "title": "Palestra oEmbed",
            "channel": "Canal oEmbed",
            "url": SAMPLE_URL,
        }

        with patch.dict(sys.modules, {"youtube_transcript_api": fake_ytt_mod}), \
             patch.object(ytmp3, "get_video_metadata_oembed", return_value=oembed_meta) as mock_oembed, \
             patch.object(ytmp3, "get_video_metadata", side_effect=AssertionError("Should not call yt-dlp")):
            result = ytmp3.extract_clean_transcript(SAMPLE_URL, language="pt")

        mock_oembed.assert_called_once_with(SAMPLE_URL)
        assert result["title"] == "Palestra oEmbed"
        assert result["channel"] == "Canal oEmbed"
        assert result["text"] == "Fast path caption."
        assert result["source"] == "youtube_transcript_api"
