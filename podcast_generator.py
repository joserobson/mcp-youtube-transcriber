"""Podcast/lecture script generator with strict editorial rules and optional LLM backends."""

from __future__ import annotations

import os
import re
from typing import Callable

TIMESTAMP_PATTERN = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b|\[\d{1,2}:\d{2}(?::\d{2})?\]")

OPENING_TEMPLATES: dict[str, str] = {
    "pt": (
        "Este é um resumo em formato de aula produzido por inteligência artificial "
        "a partir da palestra \"{title}\", do canal {channel}. "
        "O link para o vídeo original está disponível na descrição."
    ),
    "en": (
        "This is an AI-generated lecture summary based on the talk \"{title}\" "
        "from the channel {channel}. "
        "The link to the original video is available in the description."
    ),
    "es": (
        "Este es un resumen en formato de clase generado por inteligencia artificial "
        "a partir de la charla \"{title}\", del canal {channel}. "
        "El enlace al video original está disponible en la descripción."
    ),
}


def _normalize_lang(language: str) -> str:
    low = (language or "pt-BR").strip().lower()
    if low.startswith("pt"):
        return "pt"
    if low.startswith("en"):
        return "en"
    if low.startswith("es"):
        return "es"
    return "en"


def build_mandatory_opening(title: str, channel: str, language: str = "pt-BR") -> str:
    """Build the required opening paragraph citing AI summary, title, channel, and description link."""
    lang_key = _normalize_lang(language)
    template = OPENING_TEMPLATES[lang_key]
    return template.format(title=title.strip(), channel=channel.strip())


def build_podcast_prompt(
    transcript_text: str,
    title: str,
    channel: str,
    url: str,
    language: str = "pt-BR",
) -> str:
    """Build a strict, explicit prompt for any LLM (host agent or API) to generate the script."""
    opening = build_mandatory_opening(title=title, channel=channel, language=language)
    return (
        "PERFIL E PAPEL:\n"
        "Você é um roteirista educacional especialista em transformar palestras em aulas/podcasts claros e envolventes.\n\n"
        "REGRAS OBRIGATÓRIAS (SIGA RIGOROSAMENTE):\n"
        f"1. Idioma de saída: {language}.\n"
        f"2. Abertura obrigatória (use exatamente esta ideia logo no início):\n   \"{opening}\"\n"
        "3. Formato: texto corrido, didático e fluido, pronto para ser narrado em voz alta (TTS).\n"
        "4. Sem timestamps: NUNCA inclua timestamps (como [00:00] ou 12:34), marcadores de cena, bullets ou markdown.\n"
        "5. Fidelidade estrita: baseie-se EXCLUSIVAMENTE na transcrição fornecida. "
        "NÃO invente exemplos externos, dados, citações ou fatos que não estejam na palestra.\n"
        "6. Naturalidade no idioma e nomes próprios: traduza conceitos descritivos para o idioma de saída "
        "(ex.: em pt-BR prefira 'análise comportamental de código' e 'programação com agentes'), "
        "mantendo apenas nomes próprios, nomes de produtos/métricas e termos técnicos inevitáveis (ex.: token, GitHub, Code Health, MCP).\n"
        "7. Estrutura recomendada: Abertura obrigatória -> Contexto/Tese central -> "
        "Desenvolvimento organizado dos principais pontos -> Fechamento com Destaques e Pontos Práticos "
        "(sintetizando em texto corrido de 3 a 5 aprendizados-chave falados na palestra para quem desenvolve software ou estuda IA).\n\n"
        "METADADOS DA PALESTRA:\n"
        f"- Título: {title}\n"
        f"- Canal: {channel}\n"
        f"- URL original: {url}\n\n"
        "TRANSCRIÇÃO LIMPA:\n"
        f"{transcript_text.strip()}\n"
    )


def build_translation_prompt(
    base_script: str,
    title: str,
    channel: str,
    target_language: str = "pt-BR",
) -> str:
    """Build a strict prompt to translate/adapt an already-approved script into another language."""
    opening = build_mandatory_opening(title=title, channel=channel, language=target_language)
    return (
        "PERFIL E PAPEL:\n"
        "Você é um tradutor e roteirista educacional adaptando um roteiro de aula/podcast já aprovado.\n\n"
        "REGRAS OBRIGATÓRIAS (SIGA RIGOROSAMENTE):\n"
        f"1. Idioma de destino: {target_language}.\n"
        f"2. Abertura obrigatória no idioma de destino:\n   \"{opening}\"\n"
        "3. Formato: texto corrido, natural e fluido para narração em voz alta (TTS).\n"
        "4. Sem timestamps: NUNCA inclua timestamps, bullets ou markdown.\n"
        "5. Naturalidade no idioma de destino: traduza conceitos descritivos para o idioma de destino "
        "(evitando expressões longas em inglês no meio da frase), mantendo apenas nomes próprios, produtos e termos técnicos inevitáveis (ex.: token, GitHub, Code Health, MCP).\n"
        "6. Fidelidade estrita e fechamento: traduza e adapte o roteiro-base sem acrescentar exemplos externos, "
        "garantindo ao final a seção falada de Destaques e Pontos Práticos (em texto corrido) para quem desenvolve software ou estuda IA.\n\n"
        "ROTEIRO-BASE A TRADUZIR:\n"
        f"{base_script.strip()}\n"
    )


def validate_script(
    script: str,
    title: str,
    channel: str,
    language: str = "pt-BR",
) -> list[str]:
    """Return a list of validation errors; empty list means the script is compliant."""
    errors: list[str] = []
    text = (script or "").strip()
    if not text:
        return ["Roteiro vazio."]

    if TIMESTAMP_PATTERN.search(text):
        errors.append("O roteiro contém timestamps, o que é proibido.")

    low = text.lower()
    if title.strip().lower() not in low:
        errors.append("Abertura/roteiro não cita o título da palestra.")
    if channel.strip().lower() not in low:
        errors.append("Abertura/roteiro não cita o canal original.")

    lang_key = _normalize_lang(language)
    ai_markers = ("inteligência artificial", "ia", "artificial intelligence", "ai-generated", "ai ")
    if not any(m in low for m in ai_markers):
        errors.append("Abertura não informa que se trata de um resumo feito por IA.")

    desc_word = {"pt": "descrição", "en": "description", "es": "descripción"}[lang_key]
    if desc_word not in low:
        errors.append(f"Abertura não informa que o link original está na {desc_word}.")

    return errors


def _default_llm_from_env(provider: str | None = None, api_key: str | None = None) -> Callable[[str], str]:
    """Create an optional standalone LLM callable from environment variables / API keys."""
    gemini_key = api_key if provider == "gemini" else os.environ.get("GEMINI_API_KEY")
    openai_key = api_key if provider == "openai" else os.environ.get("OPENAI_API_KEY")

    if provider == "openai" or (not provider and not gemini_key and openai_key):
        if not openai_key:
            raise RuntimeError("OPENAI_API_KEY não configurada.")
        from openai import OpenAI

        client = OpenAI(api_key=openai_key)

        def _call_openai(prompt: str) -> str:
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
            )
            return resp.choices[0].message.content or ""

        return _call_openai

    if gemini_key:
        from google import genai

        client = genai.Client(api_key=gemini_key)

        def _call_gemini(prompt: str) -> str:
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            return resp.text or ""

        return _call_gemini

    raise RuntimeError(
        "Nenhuma API key de LLM configurada (GEMINI_API_KEY ou OPENAI_API_KEY). "
        "No modo Skill/MCP, o próprio agente (Antigravity/Claude/Codex) deve gerar o roteiro "
        "usando build_podcast_prompt() e validate_script()."
    )


def generate_podcast_scripts(
    transcript_data: dict[str, str],
    languages: list[str] | None = None,
    llm_fn: Callable[[str], str] | None = None,
    provider: str | None = None,
    api_key: str | None = None,
) -> dict[str, str]:
    """Generate validated podcast/lecture scripts in one or more languages."""
    target_langs = languages or ["pt-BR"]
    caller = llm_fn or _default_llm_from_env(provider=provider, api_key=api_key)

    title = transcript_data["title"]
    channel = transcript_data["channel"]
    url = transcript_data["url"]
    text = transcript_data["text"]

    scripts: dict[str, str] = {}
    for lang in target_langs:
        prompt = build_podcast_prompt(
            transcript_text=text,
            title=title,
            channel=channel,
            url=url,
            language=lang,
        )
        raw_script = caller(prompt).strip()
        errors = validate_script(raw_script, title=title, channel=channel, language=lang)
        if errors:
            raise ValueError(f"Roteiro inválido para {lang}: {'; '.join(errors)}")
        scripts[lang] = raw_script

    return scripts
