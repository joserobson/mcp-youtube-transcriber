import sys
import os
import subprocess
from mcp.server.fastmcp import FastMCP

# Cria o servidor MCP
mcp = FastMCP("YouTube Transcriber")

# O diretório atual onde o script está
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
YTMP3_SCRIPT = os.path.join(BASE_DIR, "ytmp3.py")

def run_cli_command(args):
    """Função auxiliar para rodar o ytmp3.py e capturar a saída sem quebrar o MCP stdio."""
    cmd = [sys.executable, YTMP3_SCRIPT] + args
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=BASE_DIR, encoding='utf-8')
    if result.returncode != 0:
        return f"Erro ao executar comando:\n{result.stderr}\n{result.stdout}"
    return f"Sucesso:\n{result.stdout}"

@mcp.tool()
def download_youtube_audio(url: str, output: str = None) -> str:
    """
    Baixa um vídeo do YouTube e converte para MP3.
    
    Args:
        url: A URL do vídeo do YouTube.
        output: Opcional. Nome do arquivo MP3 de saída.
    """
    args = ["download", url]
    if output:
        args.extend(["-o", output])
    return run_cli_command(args)

@mcp.tool()
def transcribe_audio(source: str, model: str = "small", language: str = "pt", timestamps: bool = False) -> str:
    """
    Transcreve áudio de um arquivo MP3 local ou URL do YouTube para texto.
    
    Args:
        source: URL do YouTube ou caminho local do arquivo MP3.
        model: Modelo do Whisper ('tiny', 'base', 'small', 'medium', 'large').
        language: Idioma ('pt', 'en', 'es', 'auto').
        timestamps: Se True, inclui marcas de tempo [HH:MM:SS] no texto.
    """
    args = ["transcribe", source, "-m", model, "-l", language]
    if timestamps:
        args.append("--timestamps")
    return run_cli_command(args)

@mcp.tool()
def cut_audio(input_file: str, start: str, end: str, output: str = None) -> str:
    """
    Corta um trecho do MP3.
    
    Args:
        input_file: Arquivo MP3 local.
        start: Tempo inicial (ex: '0:00', '90').
        end: Tempo final (ex: '1:30', 'end').
        output: Opcional. Arquivo MP3 de saída.
    """
    args = ["cut", input_file, start, end]
    if output:
        args.extend(["-o", output])
    return run_cli_command(args)

@mcp.tool()
def auto_youtube_workflow(url: str, segments: list[str], output: str = None) -> str:
    """
    Baixa do YouTube, aplica cortes específicos e junta tudo em um único arquivo.
    
    Args:
        url: URL do vídeo.
        segments: Lista de segmentos no formato 'START-END' (ex: ['0:00-1:00', '2:30-end']).
        output: Opcional. Arquivo MP3 final.
    """
    args = ["auto", url]
    args.extend(segments)
    if output:
        args.extend(["-o", output])
    return run_cli_command(args)


@mcp.tool()
def extract_clean_transcript(url: str, language: str = "pt", model: str = "small") -> str:
    """
    Extrai transcrição limpa (sem timestamps) e metadados do YouTube.
    Tenta primeiro legendas existentes (youtube-transcript-api / yt-dlp) e usa Whisper como fallback.

    Args:
        url: URL do vídeo do YouTube.
        language: Idioma preferido ('pt', 'en', 'es', 'auto').
        model: Modelo Whisper caso precise de fallback ('tiny', 'base', 'small', 'medium', 'large').
    """
    import json
    import ytmp3

    data = ytmp3.extract_clean_transcript(url=url, language=language, model=model)
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
def prepare_podcast_prompt(
    transcript_text: str,
    title: str,
    channel: str,
    url: str,
    language: str = "pt-BR",
) -> str:
    """
    Gera o prompt com regras rígidas e perfil editorial para a LLM do ambiente (Antigravity/Claude/Codex)
    produzir o roteiro de aula/podcast sem timestamps e sem inventar exemplos externos.
    """
    import podcast_generator

    return podcast_generator.build_podcast_prompt(
        transcript_text=transcript_text,
        title=title,
        channel=channel,
        url=url,
        language=language,
    )


@mcp.tool()
def prepare_podcast_translation_prompt(
    base_script: str,
    title: str,
    channel: str,
    target_language: str = "pt-BR",
) -> str:
    """
    Gera o prompt para traduzir/adaptar um roteiro já pronto para outro idioma,
    sem precisar reprocessar a transcrição bruta do YouTube.
    """
    import podcast_generator

    return podcast_generator.build_translation_prompt(
        base_script=base_script,
        title=title,
        channel=channel,
        target_language=target_language,
    )


@mcp.tool()
def validate_podcast_script(
    script: str,
    title: str,
    channel: str,
    language: str = "pt-BR",
) -> str:
    """
    Valida se o roteiro gerado segue todas as regras (abertura obrigatória com créditos,
    aviso de IA, menção ao link na descrição e ausência de timestamps).
    """
    import json
    import podcast_generator

    errors = podcast_generator.validate_script(
        script=script,
        title=title,
        channel=channel,
        language=language,
    )
    return json.dumps({"valid": len(errors) == 0, "errors": errors}, ensure_ascii=False)


@mcp.tool()
def create_podcast_video(
    script_text: str,
    title: str,
    output_filename: str = "podcast.mp4",
    provider: str = "edge-tts",
    language: str = "pt-BR",
    voice: str = None,
    subtitle: str = "Resumo em formato de aula • Gerado por IA",
    translated_title: str = None,
    keep_audio: bool = False,
) -> str:
    """
    Converte o roteiro em MP3 via TTS ('edge-tts', 'openai' ou 'elevenlabs')
    e gera um vídeo MP4 1080p com capa estática contendo o título da palestra.
    """
    import json
    from pathlib import Path
    import tts_video

    out_path = Path(BASE_DIR) / "output" / Path(output_filename).name
    if not str(out_path).lower().endswith(".mp4"):
        out_path = out_path.with_suffix(".mp4")

    result = tts_video.create_podcast_video(
        script_text=script_text,
        title=title,
        output_mp4=out_path,
        provider_name=provider,
        language=language,
        voice=voice,
        subtitle=subtitle,
        translated_title=translated_title,
        keep_audio=keep_audio,
    )
    return json.dumps(result, ensure_ascii=False)


@mcp.tool()
def upload_youtube_video(
    video_path: str,
    title: str,
    original_title: str,
    channel: str,
    original_url: str,
    privacy_status: str = "private",
    extra_notes: str = "",
) -> str:
    """
    Envia o vídeo MP4 para o YouTube via YouTube Data API v3 como 'private' ou 'unlisted',
    preenchendo título e descrição com créditos e link original.
    """
    import json
    import youtube_uploader

    result = youtube_uploader.upload_video(
        video_path=video_path,
        title=title,
        original_title=original_title,
        channel=channel,
        original_url=original_url,
        privacy_status=privacy_status,
        extra_notes=extra_notes,
    )
    return json.dumps(result, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
