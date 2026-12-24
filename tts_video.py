"""Text-to-Speech (decoupled providers) and 1080p MP4 video generator using FFmpeg."""

from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile
import textwrap
from abc import ABC, abstractmethod
from pathlib import Path

EDGE_DEFAULT_VOICES: dict[str, str] = {
    "pt": "pt-BR-AntonioNeural",
    "en": "en-US-AndrewNeural",
    "es": "es-ES-AlvaroNeural",
}


class TTSProvider(ABC):
    """Abstract base class for TTS backends."""

    @abstractmethod
    def synthesize(self, text: str, output_mp3: Path, language: str = "pt-BR", voice: str | None = None) -> Path:
        """Convert text into an MP3 file at output_mp3."""


class EdgeTTSProvider(TTSProvider):
    """Free Microsoft Edge neural TTS via edge-tts."""

    def synthesize(self, text: str, output_mp3: Path, language: str = "pt-BR", voice: str | None = None) -> Path:
        import edge_tts

        output_mp3 = Path(output_mp3)
        output_mp3.parent.mkdir(parents=True, exist_ok=True)
        lang_prefix = (language or "pt-BR").split("-")[0].lower()
        chosen_voice = voice or EDGE_DEFAULT_VOICES.get(lang_prefix, "pt-BR-AntonioNeural")

        async def _run() -> None:
            communicate = edge_tts.Communicate(text, chosen_voice)
            await communicate.save(str(output_mp3))

        asyncio.run(_run())
        return output_mp3


class OpenAITTSProvider(TTSProvider):
    """OpenAI Audio Speech TTS backend."""

    def __init__(self, api_key: str | None = None, model: str = "tts-1") -> None:
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self.model = model

    def synthesize(self, text: str, output_mp3: Path, language: str = "pt-BR", voice: str | None = None) -> Path:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY não configurada para OpenAI TTS.")
        from openai import OpenAI

        output_mp3 = Path(output_mp3)
        output_mp3.parent.mkdir(parents=True, exist_ok=True)
        client = OpenAI(api_key=self.api_key)
        response = client.audio.speech.create(
            model=self.model,
            voice=voice or "onyx",
            input=text,
        )
        response.stream_to_file(str(output_mp3))
        return output_mp3


class ElevenLabsTTSProvider(TTSProvider):
    """ElevenLabs TTS backend."""

    def __init__(self, api_key: str | None = None, model_id: str = "eleven_multilingual_v2") -> None:
        self.api_key = api_key or os.environ.get("ELEVENLABS_API_KEY")
        self.model_id = model_id

    def synthesize(self, text: str, output_mp3: Path, language: str = "pt-BR", voice: str | None = None) -> Path:
        if not self.api_key:
            raise RuntimeError("ELEVENLABS_API_KEY não configurada para ElevenLabs TTS.")
        from elevenlabs.client import ElevenLabs

        output_mp3 = Path(output_mp3)
        output_mp3.parent.mkdir(parents=True, exist_ok=True)
        client = ElevenLabs(api_key=self.api_key)
        audio_stream = client.text_to_speech.convert(
            voice_id=voice or "JBFqnCBsd6RMkjVDRZzb",
            model_id=self.model_id,
            text=text,
            output_format="mp3_44100_128",
        )
        with output_mp3.open("wb") as f:
            for chunk in audio_stream:
                if chunk:
                    f.write(chunk)
        return output_mp3


def get_tts_provider(name: str = "edge-tts", api_key: str | None = None) -> TTSProvider:
    """Factory returning a decoupled TTSProvider by name."""
    key = (name or "edge-tts").strip().lower()
    if key in ("edge", "edge-tts"):
        return EdgeTTSProvider()
    if key == "openai":
        return OpenAITTSProvider(api_key=api_key)
    if key == "elevenlabs":
        return ElevenLabsTTSProvider(api_key=api_key)
    raise ValueError(f"Provedor TTS desconhecido: '{name}'. Use 'edge-tts', 'openai' ou 'elevenlabs'.")


def _load_font(size: int):
    from PIL import ImageFont

    for candidate in ("arial.ttf", "DejaVuSans-Bold.ttf", "seguiemj.ttf"):
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def generate_cover_image(
    title: str,
    output_path: Path,
    subtitle: str = "Resumo em formato de aula • Gerado por IA",
) -> Path:
    """Create a 1920x1080 static PNG cover image with the lecture title."""
    from PIL import Image, ImageDraw

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    width, height = 1920, 1080
    img = Image.new("RGB", (width, height), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)

    # Subtle accent bar
    draw.rectangle([(140, 260), (160, 820)], fill=(56, 189, 248))

    title_font = _load_font(64)
    sub_font = _load_font(34)

    wrapped = textwrap.fill(title.strip(), width=36)
    draw.multiline_text((210, 320), wrapped, fill=(248, 250, 252), font=title_font, spacing=18)
    draw.text((210, 760), subtitle, fill=(148, 163, 184), font=sub_font)

    img.save(output_path, format="PNG")
    return output_path


def mux_cover_and_audio(cover_png: Path, audio_mp3: Path, output_mp4: Path) -> Path:
    """Combine a static 1080p cover image and MP3 audio into an MP4 video via FFmpeg."""
    output_mp4 = Path(output_mp4)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-y",
        "-loop", "1",
        "-i", str(cover_png),
        "-i", str(audio_mp3),
        "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2",
        "-c:v", "libx264",
        "-tune", "stillimage",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(output_mp4),
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"FFmpeg falhou ao gerar MP4: {err}")
    return output_mp4


def create_podcast_video(
    script_text: str,
    title: str,
    output_mp4: str | Path,
    provider_name: str = "edge-tts",
    language: str = "pt-BR",
    voice: str | None = None,
    subtitle: str = "Resumo em formato de aula • Gerado por IA",
    api_key: str | None = None,
    keep_audio: bool = False,
) -> dict[str, str]:
    """Full TTS + cover + FFmpeg 1080p MP4 pipeline."""
    out_mp4 = Path(output_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    provider = get_tts_provider(provider_name, api_key=api_key)

    if keep_audio:
        mp3_path = out_mp4.with_suffix(".mp3")
        cover_path = out_mp4.with_suffix(".png")
        provider.synthesize(script_text, mp3_path, language=language, voice=voice)
        generate_cover_image(title, cover_path, subtitle=subtitle)
        mux_cover_and_audio(cover_path, mp3_path, out_mp4)
        return {"mp4_path": str(out_mp4), "mp3_path": str(mp3_path), "cover_path": str(cover_path)}

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        mp3_path = tmp / "narration.mp3"
        cover_path = tmp / "cover.png"
        provider.synthesize(script_text, mp3_path, language=language, voice=voice)
        generate_cover_image(title, cover_path, subtitle=subtitle)
        mux_cover_and_audio(cover_path, mp3_path, out_mp4)

    return {"mp4_path": str(out_mp4)}
