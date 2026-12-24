# 🎧 YouTube MP3 Downloader & Transcriber Skill

[🇺🇸 English](README.md) | [🇧🇷 Português](README-pt.md) | [🇪🇸 Español](README-es.md) | [🇨🇳 中文](README-zh.md)

A ready-to-use Skill / Tool for agentic AI assistants (such as **Claude Code**, **Antigravity CLI**, **Codex**) and also for direct Command Line (CLI) usage.

It allows you to download any YouTube video or livestream in high-quality MP3 format and automatically transcribe the content into text (with timestamps) using the **OpenAI Whisper** model.

---

## 📁 Skill Structure

```text
youtube-transcriber-skill/
├── SKILL.md          # Skill definition file for Claude / AI
├── mcp_server.py     # MCP Server for native AI integration
├── ytmp3.py          # Main Python script (CLI)
├── requirements.txt  # Python dependencies
└── README.md         # Documentation and user guide
```

---

## 🛠️ Installing Dependencies

Install all necessary dependencies by running:

```bash
pip install -r requirements.txt
```

> **Tip:** `yt-dlp` automatically detects if you have `Node.js` installed on your system to bypass YouTube's download speed limits.

---

## 🤖 How to use as a Skill in Claude Code / Antigravity

To register this as a Skill in your AI assistant, copy this folder to your project's or global skills directory:

- **Current project:** copy the folder to `.claude/skills/youtube-transcriber`
- **Global user:** copy to `~/.claude/skills/youtube-transcriber`

After that, simply ask the assistant in natural language:
- *"Download and transcribe the video https://youtube.com/live/..."*
- *"Extract the MP3 from this livestream and give me the transcription with timestamps."*

---

## 🔌 How to use via MCP (Model Context Protocol)

The project now natively supports **MCP**! This means you can plug this tool directly into Claude Desktop or Cursor as official tools, without needing to type terminal commands.

### In Claude Desktop
1. Edit the Claude Desktop configuration file:
   - Windows: `%APPDATA%\Claude\claude_desktop_config.json`
   - Mac: `~/Library/Application Support/Claude/claude_desktop_config.json`
2. Add the server pointing to the local Python script:
```json
{
  "mcpServers": {
    "youtube-transcriber": {
      "command": "python",
      "args": ["ABSOLUTE_PATH_HERE/youtube-transcriber-skill/mcp_server.py"]
    }
  }
}
```
3. Restart Claude Desktop. Claude will now have the tools `download_youtube_audio`, `transcribe_audio`, etc.

### In Cursor IDE
1. Open Cursor Settings > **Features** > **MCP**.
2. Click on **+ Add New MCP Server**.
3. Select the type **command**.
4. Type: `python ABSOLUTE_PATH_HERE/youtube-transcriber-skill/mcp_server.py`

---

## 💻 How to use via Command Line (CLI)

You can also use the `ytmp3.py` script directly:

### 1. Transcribe Video or Livestream to Text
```bash
python ytmp3.py transcribe "https://youtube.com/live/FL_ID" --timestamps -m small -l pt
```

### 2. Just Download the MP3
```bash
python ytmp3.py download "https://youtube.com/watch?v=XYZ" -o "my_song.mp3"
```

### 3. Cut MP3 Segments
```bash
python ytmp3.py cut "my_song.mp3" 0:30 2:45 -o "cut.mp3"
```

### 4. Auto Mode (Download + Cut Specific Segments)
```bash
python ytmp3.py auto "https://youtube.com/watch?v=XYZ" 0:00-1:30 4:00-end -o "edited.mp3"
```

---

## 🎙️ Podcast / Lecture Summary Video Pipeline

In addition to MP3 download and Whisper transcription, the project includes a pipeline to turn YouTube talks/lectures into narrated 1080p summary videos:

- **Clean Transcript Fast Path (`ytmp3.py`):** `extract_clean_transcript` uses `youtube-transcript-api` + public `oEmbed` metadata (avoiding `yt-dlp` bot checks when captions exist), with fallback to `yt-dlp` VTT and Whisper.
- **Script Generation (`podcast_generator.py`):** Structured prompt rules for the environment LLM (no external LLM API key required), plus `build_translation_prompt` to adapt scripts to other languages.
- **TTS & 1080p Video (`tts_video.py`):** Supports `edge-tts`, `openai`, and `elevenlabs`, generates a 1920x1080 cover (with optional `translated_title`), and applies `pt-BR` pronunciation hints for technical terms.
- **Optional YouTube Upload (`youtube_uploader.py`):** Uploads the generated MP4 via YouTube Data API v3 (`private` or `unlisted` only) using `client_secrets.json` (OAuth 2.0 Desktop app).

---

## 🍪 Troubleshooting YouTube Bot Checks (`cookies.txt`)

If `yt-dlp` is blocked by YouTube (`Sign in to confirm you're not a bot` or `HTTP Error 429`), you can bypass it using cookies:

1. **Recommended (`cookies.txt`):** Export your YouTube session cookies from your browser (e.g., using *Get cookies.txt LOCALLY*) and save the file as `cookies.txt` inside `youtube-transcriber-skill/` (or set the `YTMP3_COOKIES` environment variable).
2. **Browser Cookies (`YTMP3_COOKIES_BROWSER`):** Set `YTMP3_COOKIES_BROWSER=chrome` (or `edge` / `firefox`). **Important:** You must **close the browser completely** (including background processes) before running, otherwise the browser locks its cookie database.

---

## 📜 License

Feel free to use, modify, and push to your GitHub!
