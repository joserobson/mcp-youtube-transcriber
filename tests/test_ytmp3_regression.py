"""Regression tests for existing ytmp3.py functionality."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ytmp3


class TestTimeHelpers:
    def test_parse_time_mm_ss(self):
        assert ytmp3.parse_time("1:30") == 90_000

    def test_parse_time_hh_mm_ss(self):
        assert ytmp3.parse_time("0:02:30") == 150_000

    def test_parse_time_seconds(self):
        assert ytmp3.parse_time("90.5") == 90_500

    def test_parse_time_end(self):
        assert ytmp3.parse_time("end", total_duration_ms=123_000) == 123_000

    def test_parse_time_end_without_duration_raises(self):
        with pytest.raises(ytmp3.click.BadParameter):
            ytmp3.parse_time("end")

    def test_format_duration_minutes(self):
        assert ytmp3.format_duration(90_000) == "1:30"

    def test_format_duration_hours(self):
        assert ytmp3.format_duration(3_661_000) == "1:01:01"


class TestUrlAndFilenameHelpers:
    def test_extract_video_id_watch(self):
        assert ytmp3._extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_extract_video_id_youtu_be(self):
        assert ytmp3._extract_video_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_extract_video_id_shorts(self):
        assert ytmp3._extract_video_id("https://youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_extract_video_id_invalid(self):
        assert ytmp3._extract_video_id("not-a-url") is None

    def test_sanitize_removes_invalid_chars(self):
        assert ytmp3._sanitize('Aula: Python / *Test*? "Ok"') == "Aula Python  Test Ok"

    def test_sanitize_empty_fallback(self):
        assert ytmp3._sanitize("...") == "audio"

    def test_is_url(self):
        assert ytmp3._is_url("https://youtube.com/watch?v=123") is True
        assert ytmp3._is_url("http://example.com") is True
        assert ytmp3._is_url("local_file.mp3") is False


class TestTranscribeRegression:
    def test_transcribe_with_timestamps_keeps_default_format(self, tmp_path):
        mp3_file = tmp_path / "sample.mp3"
        mp3_file.write_bytes(b"fake-mp3")
        out_file = tmp_path / "sample.txt"

        fake_model = MagicMock()
        fake_model.transcribe.return_value = {
            "language": "pt",
            "text": "Olá mundo. Tudo bem.",
            "segments": [
                {"start": 0.0, "text": " Olá mundo."},
                {"start": 65.0, "text": " Tudo bem."},
            ],
        }
        fake_whisper = MagicMock()
        fake_whisper.load_model.return_value = fake_model

        runner = CliRunner()
        with patch.dict(sys.modules, {"whisper": fake_whisper}):
            result = runner.invoke(
                ytmp3.cli,
                ["transcribe", str(mp3_file), "-o", str(out_file), "--timestamps", "-m", "tiny", "-l", "pt"],
            )

        assert result.exit_code == 0, result.output
        content = out_file.read_text(encoding="utf-8")
        assert content == "[0:00] Olá mundo.\n[1:05] Tudo bem."

    def test_transcribe_without_timestamps_keeps_plain_text(self, tmp_path):
        mp3_file = tmp_path / "sample2.mp3"
        mp3_file.write_bytes(b"fake-mp3")
        out_file = tmp_path / "sample2.txt"

        fake_model = MagicMock()
        fake_model.transcribe.return_value = {
            "language": "pt",
            "text": " Texto limpo do whisper. ",
            "segments": [],
        }
        fake_whisper = MagicMock()
        fake_whisper.load_model.return_value = fake_model

        runner = CliRunner()
        with patch.dict(sys.modules, {"whisper": fake_whisper}):
            result = runner.invoke(
                ytmp3.cli,
                ["transcribe", str(mp3_file), "-o", str(out_file)],
            )

        assert result.exit_code == 0, result.output
        assert out_file.read_text(encoding="utf-8") == "Texto limpo do whisper."
