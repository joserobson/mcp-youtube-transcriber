"""Tests for tts_video.py (decoupled TTS providers, 1080p cover generation, and FFmpeg muxing)."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tts_video


class TestTTSProviders:
    def test_get_tts_provider_rejects_unknown(self):
        with pytest.raises(ValueError, match="desconhecido"):
            tts_video.get_tts_provider("unknown_provider")

    def test_edge_tts_provider_synthesizes_mp3(self, tmp_path):
        out_mp3 = tmp_path / "out.mp3"

        async def fake_save(path):
            Path(path).write_bytes(b"edge-mp3-data")

        fake_comm = MagicMock()
        fake_comm.save = fake_save
        fake_edge_mod = MagicMock()
        fake_edge_mod.Communicate.return_value = fake_comm

        with patch.dict(sys.modules, {"edge_tts": fake_edge_mod}):
            provider = tts_video.get_tts_provider("edge-tts")
            result = provider.synthesize("Olá mundo", out_mp3, language="pt-BR")

        assert result == out_mp3
        assert out_mp3.read_bytes() == b"edge-mp3-data"
        fake_edge_mod.Communicate.assert_called_once()

    def test_pronunciation_hints_adapt_tech_terms_for_pt_only(self):
        pt_out = tts_video.apply_tts_pronunciation_hints(
            "Menos tokens, sem bugs no GitHub e com Code Health alto.",
            language="pt-BR",
        )
        assert "tôukens" in pt_out
        assert "bâgs" in pt_out
        assert "Guit Râb" in pt_out
        assert "Côud Rélf" in pt_out

        en_out = tts_video.apply_tts_pronunciation_hints(
            "Fewer tokens and bugs on GitHub.",
            language="en",
        )
        assert en_out == "Fewer tokens and bugs on GitHub."

    def test_openai_tts_provider_synthesizes_mp3(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
        out_mp3 = tmp_path / "openai.mp3"

        fake_resp = MagicMock()
        fake_resp.stream_to_file = MagicMock(side_effect=lambda p: Path(p).write_bytes(b"openai-mp3"))
        fake_client = MagicMock()
        fake_client.audio.speech.create.return_value = fake_resp
        fake_openai_mod = MagicMock(OpenAI=MagicMock(return_value=fake_client))

        with patch.dict(sys.modules, {"openai": fake_openai_mod}):
            provider = tts_video.get_tts_provider("openai")
            result = provider.synthesize("Texto teste", out_mp3)

        assert result == out_mp3
        assert out_mp3.read_bytes() == b"openai-mp3"

    def test_elevenlabs_tts_provider_synthesizes_mp3(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ELEVENLABS_API_KEY", "el-test")
        out_mp3 = tmp_path / "eleven.mp3"

        fake_client = MagicMock()
        fake_client.text_to_speech.convert.return_value = [b"chunk1", b"chunk2"]
        fake_el_client_mod = MagicMock(ElevenLabs=MagicMock(return_value=fake_client))
        fake_el_mod = MagicMock(client=fake_el_client_mod)

        with patch.dict(sys.modules, {"elevenlabs": fake_el_mod, "elevenlabs.client": fake_el_client_mod}):
            provider = tts_video.get_tts_provider("elevenlabs")
            result = provider.synthesize("Texto teste", out_mp3)

        assert result == out_mp3
        assert out_mp3.read_bytes() == b"chunk1chunk2"


class TestCoverAndVideoGeneration:
    def test_generate_cover_image_creates_1080p_png(self, tmp_path):
        cover_path = tmp_path / "cover.png"
        result = tts_video.generate_cover_image(
            title="Arquitetura Limpa e Testes Automatizados",
            output_path=cover_path,
            subtitle="Resumo por IA • Canal Dev",
        )
        assert result == cover_path
        assert cover_path.exists()
        assert cover_path.stat().st_size > 0

    def test_generate_cover_image_supports_translated_title(self, tmp_path):
        cover_path = tmp_path / "cover_pt.png"
        result = tts_video.generate_cover_image(
            title="AI-Friendly Code: The Missing Link",
            output_path=cover_path,
            subtitle="Resumo por IA • Canal Dev",
            translated_title="Código Amigável para IA: O Elo Perdido",
        )
        assert result == cover_path
        assert cover_path.exists()
        assert cover_path.stat().st_size > 0

    def test_mux_cover_and_audio_invokes_ffmpeg_1080p(self, tmp_path):
        cover = tmp_path / "cover.png"
        audio = tmp_path / "audio.mp3"
        out_mp4 = tmp_path / "video.mp4"
        cover.write_bytes(b"png")
        audio.write_bytes(b"mp3")

        fake_proc = MagicMock(returncode=0, stderr=b"")
        with patch("tts_video.subprocess.run", return_value=fake_proc) as mock_run:
            result = tts_video.mux_cover_and_audio(cover, audio, out_mp4)

        assert result == out_mp4
        cmd = mock_run.call_args[0][0]
        assert cmd[0] == "ffmpeg"
        assert str(cover) in cmd
        assert str(audio) in cmd
        assert str(out_mp4) in cmd
        assert "1920:1080" in " ".join(cmd)

    def test_create_podcast_video_runs_full_pipeline(self, tmp_path):
        out_mp4 = tmp_path / "final.mp4"
        fake_provider = MagicMock()
        fake_provider.synthesize.side_effect = lambda text, p, **kw: Path(p).write_bytes(b"mp3") or Path(p)

        with patch("tts_video.get_tts_provider", return_value=fake_provider), \
             patch("tts_video.generate_cover_image", side_effect=lambda title, p, **kw: Path(p).write_bytes(b"png") or Path(p)), \
             patch("tts_video.mux_cover_and_audio", side_effect=lambda c, a, out: Path(out).write_bytes(b"mp4") or Path(out)):
            result = tts_video.create_podcast_video(
                script_text="Roteiro completo.",
                title="Palestra 1080p",
                output_mp4=out_mp4,
                provider_name="edge-tts",
            )

        assert result["mp4_path"] == str(out_mp4)
        assert out_mp4.exists()
