import secrets
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from .config import settings

# extension -> (magic-byte check, label). SVG/HTML are deliberately NOT allowed (stored XSS).
def _is_mp4(h: bytes) -> bool:
    return h[4:8] == b"ftyp"


ALLOWED = {
    ".jpg": lambda h: h[:3] == b"\xff\xd8\xff",
    ".jpeg": lambda h: h[:3] == b"\xff\xd8\xff",
    ".png": lambda h: h[:8] == b"\x89PNG\r\n\x1a\n",
    ".webp": lambda h: h[:4] == b"RIFF" and h[8:12] == b"WEBP",
    ".pdf": lambda h: h[:5] == b"%PDF-",
    ".mp4": _is_mp4,
    ".webm": lambda h: h[:4] == b"\x1a\x45\xdf\xa3",
    ".docx": lambda h: h[:4] == b"PK\x03\x04",
}


def upload_root() -> Path:
    p = Path(settings.upload_dir).resolve()
    p.mkdir(parents=True, exist_ok=True)
    return p


async def save_upload(file: UploadFile) -> tuple[str, int]:
    ext = Path(file.filename or "").suffix.lower()
    check = ALLOWED.get(ext)
    if not check:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, f"File type not allowed. Allowed: {', '.join(sorted(ALLOWED))}")

    limit = settings.max_upload_mb * 1024 * 1024
    name = f"{secrets.token_hex(12)}{ext}"  # never trust the client's filename
    dest = upload_root() / name
    size, head = 0, b""
    try:
        with dest.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                if not head:
                    head = chunk[:16]
                size += len(chunk)
                if size > limit:
                    raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File exceeds {settings.max_upload_mb} MB")
                out.write(chunk)
        if size == 0 or not check(head):
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "File content does not match its extension")
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    return name, size
