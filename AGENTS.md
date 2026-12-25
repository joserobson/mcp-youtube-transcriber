# Project Context — YouTube Transcriber & Summary Video Pipeline

- **Repository:** `D:\claude-worspace\youtubeconverter\youtube-transcriber-skill` (`origin`: `https://github.com/joserobson/mcp-youtube-transcriber.git`)
- **Active Feature Branch:** `feat/podcast-video-summary`
- **Tests:** `python -m pytest tests` (54 tests)

## Core Modules

- `ytmp3.py`: Original CLI (`download`, `cut`, `merge`, `auto`, `transcribe`) + `extract_clean_transcript` (fast path via `youtube-transcript-api` + `oEmbed`, fallback to `yt-dlp` VTT and Whisper).
  - Note: When `cookies.txt` or `YTMP3_COOKIES_BROWSER` is set, `_yt_dlp_cmd` does not force `player_client=android` (since `android` does not support cookies).
  - Note: `_format_ytdlp_error` displays clear instructions when YouTube blocks downloads (`Sign in to confirm...` / `429`) or when browser cookies are locked.
- `mcp_server.py`: MCP server exposing the original tools.
- `podcast_generator.py`: Prompt rules for the environment LLM (no external LLM API key required), including mandatory opening, no timestamps, closing with *Destaques e Pontos Práticos*, and `build_translation_prompt`.
- `tts_video.py`: `create_podcast_video` supporting `edge-tts`, `openai`, and `elevenlabs`; 1920x1080 cover with `translated_title`; `apply_tts_pronunciation_hints` for `pt-BR`.
- `youtube_uploader.py`: Optional YouTube Data API v3 upload (`private` or `unlisted` only) using `client_secrets.json` and `.cache/youtube_token.json` (both gitignored).

## Installed Antigravity Skills

- `youtube-transcriber`: `C:\Users\marcus.vinicius\.gemini\antigravity\skills\youtube-transcriber`
- `resumo-youtube`: `C:\Users\marcus.vinicius\.gemini\antigravity\skills\resumo-youtube` (shortcut `/resumo-youtube <URL>`, defaults: `idioma=pt-BR`, `privacidade=private`, `upload=sim`; reuses `output/<video_id>_extract.json` cache).

## Working Rules

- Do not commit or push without explicit user permission.
- Never commit `cookies.txt`, `client_secrets.json`, or `.cache/`.
