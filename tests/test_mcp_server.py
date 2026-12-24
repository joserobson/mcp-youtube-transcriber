"""Tests for mcp_server.py (regression of original tools + new podcast/video/upload tools)."""

import json
import sys
import types
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import mcp.server.fastmcp  # noqa: F401
except ImportError:
    class _StubFastMCP:
        def __init__(self, *args, **kwargs):
            pass

        def tool(self):
            return lambda fn: fn

        def run(self, *args, **kwargs):
            pass

    mcp_mod = types.ModuleType("mcp")
    mcp_server_mod = types.ModuleType("mcp.server")
    mcp_fastmcp_mod = types.ModuleType("mcp.server.fastmcp")
    mcp_fastmcp_mod.FastMCP = _StubFastMCP
    sys.modules["mcp"] = mcp_mod
    sys.modules["mcp.server"] = mcp_server_mod
    sys.modules["mcp.server.fastmcp"] = mcp_fastmcp_mod

import mcp_server


class TestOriginalMcpToolsRegression:
    def test_download_youtube_audio_unchanged(self):
        with patch.object(mcp_server, "run_cli_command", return_value="Sucesso:\nok") as mock_cli:
            res = mcp_server.download_youtube_audio("https://youtu.be/123", output="out.mp3")
        assert "Sucesso" in res
        mock_cli.assert_called_once_with(["download", "https://youtu.be/123", "-o", "out.mp3"])

    def test_transcribe_audio_unchanged(self):
        with patch.object(mcp_server, "run_cli_command", return_value="Sucesso:\nok") as mock_cli:
            res = mcp_server.transcribe_audio("https://youtu.be/123", model="small", language="pt", timestamps=True)
        assert "Sucesso" in res
        mock_cli.assert_called_once_with(
            ["transcribe", "https://youtu.be/123", "-m", "small", "-l", "pt", "--timestamps"]
        )

    def test_cut_audio_unchanged(self):
        with patch.object(mcp_server, "run_cli_command", return_value="Sucesso:\nok") as mock_cli:
            mcp_server.cut_audio("a.mp3", "0:00", "1:00", output="b.mp3")
        mock_cli.assert_called_once_with(["cut", "a.mp3", "0:00", "1:00", "-o", "b.mp3"])

    def test_auto_youtube_workflow_unchanged(self):
        with patch.object(mcp_server, "run_cli_command", return_value="Sucesso:\nok") as mock_cli:
            mcp_server.auto_youtube_workflow("https://youtu.be/123", ["0:00-1:00"], output="mix.mp3")
        mock_cli.assert_called_once_with(["auto", "https://youtu.be/123", "0:00-1:00", "-o", "mix.mp3"])


class TestNewMcpTools:
    def test_extract_clean_transcript_tool_returns_json(self):
        fake_data = {
            "title": "Palestra",
            "channel": "Canal",
            "url": "https://youtu.be/123",
            "text": "Texto limpo.",
            "source": "youtube_transcript_api",
        }
        with patch("ytmp3.extract_clean_transcript", return_value=fake_data):
            out = mcp_server.extract_clean_transcript("https://youtu.be/123", language="pt")

        parsed = json.loads(out)
        assert parsed == fake_data

    def test_prepare_podcast_prompt_tool(self):
        prompt = mcp_server.prepare_podcast_prompt(
            transcript_text="Conteúdo da palestra.",
            title="Título X",
            channel="Canal Y",
            url="https://youtu.be/123",
            language="pt-BR",
        )
        assert "Título X" in prompt
        assert "Canal Y" in prompt
        assert "Conteúdo da palestra." in prompt

    def test_prepare_podcast_translation_prompt_tool(self):
        prompt = mcp_server.prepare_podcast_translation_prompt(
            base_script="English base script.",
            title="Título X",
            channel="Canal Y",
            target_language="pt-BR",
        )
        assert "English base script." in prompt
        assert "Título X" in prompt
        assert "Canal Y" in prompt

    def test_validate_podcast_script_tool(self):
        res_bad = json.loads(
            mcp_server.validate_podcast_script(
                script="[0:10] Texto inválido",
                title="Título X",
                channel="Canal Y",
                language="pt-BR",
            )
        )
        assert res_bad["valid"] is False
        assert len(res_bad["errors"]) > 0

    def test_create_podcast_video_tool(self, tmp_path):
        with patch("tts_video.create_podcast_video", return_value={"mp4_path": str(tmp_path / "aula.mp4")}) as mock_vid:
            out = mcp_server.create_podcast_video(
                script_text="Roteiro.",
                title="Título X",
                output_filename="aula.mp4",
                provider="edge-tts",
                translated_title="Título Traduzido",
            )
        parsed = json.loads(out)
        assert parsed["mp4_path"].endswith("aula.mp4")
        assert mock_vid.call_args.kwargs["translated_title"] == "Título Traduzido"

    def test_upload_youtube_video_tool(self):
        fake_res = {
            "video_id": "vid123",
            "privacy_status": "private",
            "url": "https://www.youtube.com/watch?v=vid123",
        }
        with patch("youtube_uploader.upload_video", return_value=fake_res) as mock_up:
            out = mcp_server.upload_youtube_video(
                video_path="output/aula.mp4",
                title="Resumo: Título X",
                original_title="Título X",
                channel="Canal Y",
                original_url="https://youtu.be/123",
                privacy_status="private",
            )
        parsed = json.loads(out)
        assert parsed == fake_res
        mock_up.assert_called_once()
