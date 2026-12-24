"""Optional YouTube Data API v3 uploader for private/unlisted summary videos."""

from __future__ import annotations

import os
from pathlib import Path

ALLOWED_PRIVACY_STATUSES = ("private", "unlisted")
YOUTUBE_UPLOAD_SCOPE = ["https://www.googleapis.com/auth/youtube.upload"]


def build_video_description(
    original_title: str,
    channel: str,
    original_url: str,
    extra_notes: str = "",
) -> str:
    """Format video description with mandatory AI summary notice and original credits."""
    lines = [
        "Resumo em formato de aula produzido por inteligência artificial.",
        "",
        f"Palestra original: {original_title.strip()}",
        f"Canal original: {channel.strip()}",
        f"Link original: {original_url.strip()}",
    ]
    if extra_notes.strip():
        lines.extend(["", extra_notes.strip()])
    return "\n".join(lines)


def _get_youtube_service(
    client_secrets_file: str | Path | None = None,
    token_file: str | Path | None = None,
):
    """Authenticate via OAuth2 and return a YouTube Data API v3 service client."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    base_dir = Path(__file__).resolve().parent
    secrets_path = Path(
        client_secrets_file
        or os.environ.get("YOUTUBE_CLIENT_SECRETS")
        or base_dir / "client_secrets.json"
    )
    tok_path = Path(
        token_file
        or os.environ.get("YOUTUBE_TOKEN_FILE")
        or base_dir / ".cache" / "youtube_token.json"
    )

    creds = None
    if tok_path.exists():
        creds = Credentials.from_authorized_user_file(str(tok_path), YOUTUBE_UPLOAD_SCOPE)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not secrets_path.exists():
                raise FileNotFoundError(
                    f"Arquivo client_secrets.json não encontrado em: {secrets_path}. "
                    "Configure YOUTUBE_CLIENT_SECRETS ou coloque o arquivo na pasta do projeto."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), YOUTUBE_UPLOAD_SCOPE)
            creds = flow.run_local_server(port=0)
        tok_path.parent.mkdir(parents=True, exist_ok=True)
        tok_path.write_text(creds.to_json(), encoding="utf-8")

    return build("youtube", "v3", credentials=creds)


def upload_video(
    video_path: str | Path,
    title: str,
    original_title: str,
    channel: str,
    original_url: str,
    privacy_status: str = "private",
    tags: list[str] | None = None,
    category_id: str = "27",  # Education
    extra_notes: str = "",
    client_secrets_file: str | Path | None = None,
    token_file: str | Path | None = None,
) -> dict[str, str]:
    """Upload MP4 to YouTube as 'private' or 'unlisted' with credits in the description."""
    if privacy_status not in ALLOWED_PRIVACY_STATUSES:
        raise ValueError(
            f"privacy_status inválido: '{privacy_status}'. Apenas 'private' ou 'unlisted' são permitidos."
        )

    video_file = Path(video_path)
    if not video_file.exists():
        raise FileNotFoundError(f"Arquivo de vídeo não encontrado: {video_file}")

    from googleapiclient.http import MediaFileUpload

    youtube = _get_youtube_service(
        client_secrets_file=client_secrets_file,
        token_file=token_file,
    )

    description = build_video_description(
        original_title=original_title,
        channel=channel,
        original_url=original_url,
        extra_notes=extra_notes,
    )

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags or ["resumo", "aula", "podcast"],
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_file), chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response["id"]
    return {
        "video_id": video_id,
        "privacy_status": privacy_status,
        "url": f"https://www.youtube.com/watch?v={video_id}",
    }
