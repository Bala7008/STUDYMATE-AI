"""PDF & study document validation, safe storage, and page-aware text extraction."""

import os
import re
import uuid
from pathlib import Path
from typing import Dict, List, Tuple
from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

from app.config import get_settings

settings = get_settings()


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "document.pdf")
    clean = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip()
    return clean[:200] or "document.pdf"


async def validate_and_save_upload(file: UploadFile, user_id: int) -> Tuple[str, str, Path, int, str]:
    """Validate file extension, size, and PDF magic bytes before writing safely."""
    original_name = sanitize_filename(file.filename or "upload.pdf")
    ext = Path(original_name).suffix.lower()

    if ext not in settings.allowed_ext_set:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed types: {', '.join(sorted(settings.allowed_ext_set))}",
        )

    data = await file.read()
    size_bytes = len(data)
    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if size_bytes > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB upload limit.",
        )

    if ext == ".pdf" and not data.startswith(b"%PDF"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file header. Please upload a valid PDF document.",
        )

    user_dir = settings.upload_path / f"user_{user_id}"
    user_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = (user_dir / stored_name).resolve()

    # Prevent path traversal
    if not str(dest).startswith(str(user_dir.resolve())):
        raise HTTPException(status_code=400, detail="Invalid upload path.")

    dest.write_bytes(data)
    mime = "application/pdf" if ext == ".pdf" else "text/plain"
    return original_name, stored_name, dest, size_bytes, mime


def extract_pages(file_path: Path) -> Tuple[List[Dict], str]:
    """Extract text page by page from PDF, TXT, or MD files."""
    ext = file_path.suffix.lower()
    pages: List[Dict] = []

    if ext == ".pdf":
        reader = PdfReader(str(file_path))
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            pages.append({"page_number": idx, "text": text})
    else:
        raw = file_path.read_text(encoding="utf-8", errors="ignore").strip()
        # Split long text files into logical ~2500-char pseudo-pages for references
        block_size = 2500
        if not raw:
            pages.append({"page_number": 1, "text": ""})
        else:
            for idx, start in enumerate(range(0, len(raw), block_size), start=1):
                pages.append({"page_number": idx, "text": raw[start : start + block_size]})

    full_text = "\n\n".join(
        f"--- Page {p['page_number']} ---\n{p['text']}" for p in pages if p["text"]
    )
    return pages, full_text
