"""Tests for podcast_generator.py (strict prompt rules, validation, and optional LLM)."""

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import podcast_generator


SAMPLE_META = {
    "title": "Engenharia de Software Moderna",
    "channel": "Dev Brasil",
    "url": "https://www.youtube.com/watch?v=abc12345678",
    "text": "Nesta palestra falamos sobre testes automatizados, modularidade e clareza de código.",
}


class TestMandatoryOpeningAndPrompt:
    def test_build_mandatory_opening_pt_br(self):
        opening = podcast_generator.build_mandatory_opening(
            title=SAMPLE_META["title"],
            channel=SAMPLE_META["channel"],
            language="pt-BR",
        )
        assert "inteligência artificial" in opening.lower() or "ia" in opening.lower()
        assert SAMPLE_META["title"] in opening
        assert SAMPLE_META["channel"] in opening
        assert "descrição" in opening.lower()

    def test_build_mandatory_opening_en(self):
        opening = podcast_generator.build_mandatory_opening(
            title=SAMPLE_META["title"],
            channel=SAMPLE_META["channel"],
            language="en",
        )
        assert "ai" in opening.lower() or "artificial intelligence" in opening.lower()
        assert SAMPLE_META["title"] in opening
        assert SAMPLE_META["channel"] in opening
        assert "description" in opening.lower()

    def test_build_podcast_prompt_contains_explicit_rules_and_profile(self):
        prompt = podcast_generator.build_podcast_prompt(
            transcript_text=SAMPLE_META["text"],
            title=SAMPLE_META["title"],
            channel=SAMPLE_META["channel"],
            url=SAMPLE_META["url"],
            language="pt-BR",
        )
        assert SAMPLE_META["title"] in prompt
        assert SAMPLE_META["channel"] in prompt
        assert SAMPLE_META["text"] in prompt
        assert "sem timestamps" in prompt.lower() or "nunca inclua timestamps" in prompt.lower()
        assert "não invente" in prompt.lower()
        assert "texto corrido" in prompt.lower()
        assert "nomes próprios" in prompt.lower()
        assert "destaques" in prompt.lower()

    def test_build_translation_prompt_includes_base_script_and_target_opening(self):
        base_script = "This is an AI-generated lecture summary...\n\nIn this talk..."
        prompt = podcast_generator.build_translation_prompt(
            base_script=base_script,
            title=SAMPLE_META["title"],
            channel=SAMPLE_META["channel"],
            target_language="pt-BR",
        )
        assert base_script in prompt
        assert SAMPLE_META["title"] in prompt
        assert SAMPLE_META["channel"] in prompt
        assert "pt-br" in prompt.lower()
        assert "descrição" in prompt.lower()
        assert "sem timestamps" in prompt.lower() or "nunca inclua timestamps" in prompt.lower()
        assert "idioma de destino" in prompt.lower()
        assert "destaques" in prompt.lower()


class TestScriptValidation:
    def test_validate_script_rejects_timestamps(self):
        opening = podcast_generator.build_mandatory_opening(
            SAMPLE_META["title"], SAMPLE_META["channel"], "pt-BR"
        )
        bad_script = f"{opening}\n\n[01:23] Aqui começa a explicação."
        errors = podcast_generator.validate_script(
            bad_script, SAMPLE_META["title"], SAMPLE_META["channel"], "pt-BR"
        )
        assert any("timestamp" in e.lower() for e in errors)

    def test_validate_script_rejects_missing_credits(self):
        bad_script = "Olá! Hoje vamos falar sobre testes automatizados em texto corrido."
        errors = podcast_generator.validate_script(
            bad_script, SAMPLE_META["title"], SAMPLE_META["channel"], "pt-BR"
        )
        assert len(errors) > 0

    def test_validate_script_accepts_valid_script(self):
        opening = podcast_generator.build_mandatory_opening(
            SAMPLE_META["title"], SAMPLE_META["channel"], "pt-BR"
        )
        good_script = (
            f"{opening}\n\n"
            "Ao longo da apresentação, o palestrante destaca a importância dos testes "
            "automatizados para manter a qualidade e a clareza do código."
        )
        errors = podcast_generator.validate_script(
            good_script, SAMPLE_META["title"], SAMPLE_META["channel"], "pt-BR"
        )
        assert errors == []


class TestGeneratePodcastScript:
    def test_generate_uses_custom_llm_fn_for_multiple_languages(self):
        calls = []

        def fake_llm(prompt: str) -> str:
            calls.append(prompt)
            if "Idioma de saída: en" in prompt or "Target language: en" in prompt:
                opening = podcast_generator.build_mandatory_opening(
                    SAMPLE_META["title"], SAMPLE_META["channel"], "en"
                )
                return f"{opening}\n\nIn this lecture, the speaker explains automated testing."
            opening = podcast_generator.build_mandatory_opening(
                SAMPLE_META["title"], SAMPLE_META["channel"], "pt-BR"
            )
            return f"{opening}\n\nNesta palestra, o autor explica os testes automatizados."

        results = podcast_generator.generate_podcast_scripts(
            transcript_data=SAMPLE_META,
            languages=["pt-BR", "en"],
            llm_fn=fake_llm,
        )

        assert set(results.keys()) == {"pt-BR", "en"}
        assert len(calls) == 2
        assert SAMPLE_META["title"] in results["pt-BR"]
        assert SAMPLE_META["title"] in results["en"]

    def test_generate_raises_if_no_llm_and_no_api_key(self, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        with pytest.raises(RuntimeError, match="API"):
            podcast_generator.generate_podcast_scripts(
                transcript_data=SAMPLE_META,
                languages=["pt-BR"],
            )
