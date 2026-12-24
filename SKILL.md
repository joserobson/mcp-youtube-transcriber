---
name: youtube-transcriber
description: Baixa áudios em MP3 de vídeos do YouTube, realiza transcrição com timestamps via Whisper e, opcionalmente, transforma palestras em vídeos de resumo no formato aula/podcast 1080p prontos para publicação.
---

# YouTube Transcriber & MP3 Converter Skill

Esta skill permite baixar o áudio em formato MP3 de qualquer vídeo ou live do YouTube, realizar transcrição automática com marcas de tempo usando OpenAI Whisper e, como fluxo opcional (plus), transformar palestras do YouTube em vídeos de resumo no formato aula/podcast 1080p.

## Quando usar esta Skill

Use esta skill quando o usuário solicitar:
- "Baixe o áudio/MP3 deste vídeo do YouTube: <URL>"
- "Transcreva o vídeo do YouTube: <URL>"
- "Corte o áudio do vídeo do YouTube entre [tempo1] e [tempo2]"
- "Converta o áudio do vídeo para MP3 e faça o resumo/transcrição"
- "Transforme esta palestra do YouTube em um vídeo de resumo aula/podcast"

## Pré-requisitos
Certifique-se de que os pacotes do `requirements.txt` estão instalados:
```bash
pip install -r requirements.txt
```
Opcional para desacelerar throttling do YouTube: Node.js instalado no sistema (detectado automaticamente pelo `yt-dlp`).
Para geração de MP4 1080p: `ffmpeg` disponível no `PATH`.

---

## Comandos Disponíveis (Fluxo Principal)

### 1. Transcrever Vídeo do YouTube para Texto (com Timestamps)
```bash
python ytmp3.py transcribe "<URL_DO_VIDEO>" --timestamps -m small -l pt
```
- Opções de modelo (`-m`): `tiny`, `base`, `small` (padrão), `medium`, `large`.
- Idioma (`-l`): `pt` (padrão), `en`, `es`, `auto`.
- O resultado `.txt` é gerado na pasta `output/`.

### 2. Apenas Baixar o Áudio MP3
```bash
python ytmp3.py download "<URL_DO_VIDEO>" -o "nome_do_arquivo.mp3"
```
- O arquivo é salvo automaticamente na pasta `output/`.

### 3. Cortar Trechos do MP3
```bash
python ytmp3.py cut "output/musica.mp3" 0:00 2:30 -o "corte.mp3"
```

### 4. Modo Automático (Baixar + Cortar Trechos Específicos)
```bash
python ytmp3.py auto "<URL_DO_VIDEO>" 0:00-2:00 5:30-end -o "resultado_final.mp3"
```

---

## Fluxo Opcional (Plus): Palestra → Vídeo Aula/Podcast 1080p

Quando o usuário pedir para transformar uma palestra do YouTube em um vídeo de resumo aula/podcast:

1. **Extração limpa (sem timestamps):**
   Use a tool MCP `extract_clean_transcript(url, language="pt")` (ou `python ytmp3.py extract-clean "<URL>"`).
   Ela tenta primeiro legendas existentes (`youtube-transcript-api` e `yt-dlp`) e usa Whisper como fallback, retornando `title`, `channel`, `url` e `text`.
2. **Geração do roteiro pela LLM do ambiente (Antigravity / Claude / Codex):**
   - Chame `prepare_podcast_prompt(transcript_text, title, channel, url, language="pt-BR")` para obter o perfil e as regras rígidas.
   - **Regras obrigatórias do roteiro:**
     - Abertura citando explicitamente que é um **resumo produzido por inteligência artificial** da palestra `[título]`, do canal `[canal]`, e que o **link original está na descrição**.
     - Texto corrido, didático e fluido para narração (sem bullets, sem markdown, **sem timestamps**).
     - Fidelidade estrita à transcrição (**não inventar** exemplos externos ou fatos ausentes).
   - Valide o roteiro com `validate_podcast_script(script, title, channel, language)` antes de narrar.
   - *(Reaproveitamento para outros idiomas)*: com o roteiro-base pronto, use `prepare_podcast_translation_prompt(base_script, title, channel, target_language="pt-BR")` para adaptar diretamente sem reextrair do YouTube.
   - *(Opcional)* Para uso autônomo fora do chat, `podcast_generator.py` aceita `GEMINI_API_KEY` ou `OPENAI_API_KEY`.
3. **Narração TTS + Vídeo MP4 1080p (`tts_video.py`):**
   Chame `create_podcast_video(script_text, title, output_filename, provider="edge-tts", language="pt-BR")`.
   Suporta os provedores `edge-tts`, `openai` e `elevenlabs`, gerando capa estática 1920x1080 com o título e vídeo MP4 em `output/`.
4. **Upload opcional para o YouTube (`youtube_uploader.py`):**
   Apenas se o usuário solicitar publicação, chame `upload_youtube_video(...)` com `privacy_status="private"` (padrão) ou `"unlisted"`, incluindo créditos e link original na descrição.

---

## Diretório de Saída
Todos os arquivos MP3, MP4 e transcrições geradas são salvos por padrão no diretório `output/`.
