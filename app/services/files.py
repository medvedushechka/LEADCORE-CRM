from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from flask import current_app
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


ALLOWED_EXTENSIONS = {
    "pdf",
    "doc",
    "docx",
    "xls",
    "xlsx",
    "csv",
    "txt",
    "png",
    "jpg",
    "jpeg",
    "webp",
    "zip",
    "rar",
}


def get_upload_root() -> Path:
    upload_folder = current_app.config.get("UPLOAD_FOLDER")

    root = Path(upload_folder).resolve()
    root.mkdir(parents=True, exist_ok=True)

    return root


def is_allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False

    extension = filename.rsplit(".", 1)[1].lower()

    return extension in ALLOWED_EXTENSIONS


def save_lead_attachment_file(file: FileStorage, lead_id: int) -> dict:
    original_filename = file.filename or ""

    if not original_filename:
        raise ValueError("Файл не выбран.")

    if not is_allowed_file(original_filename):
        raise ValueError(
            "Недопустимый тип файла. Разрешены: PDF, DOC, DOCX, XLS, XLSX, CSV, TXT, PNG, JPG, WEBP, ZIP, RAR."
        )

    safe_original = secure_filename(original_filename)

    if not safe_original:
        safe_original = f"attachment_{uuid4().hex}"

    stored_filename = f"{uuid4().hex}_{safe_original}"

    relative_dir = Path("lead_attachments") / str(lead_id)
    absolute_dir = get_upload_root() / relative_dir
    absolute_dir.mkdir(parents=True, exist_ok=True)

    absolute_path = absolute_dir / stored_filename
    file.save(absolute_path)

    relative_path = relative_dir / stored_filename

    return {
        "original_filename": original_filename,
        "stored_filename": stored_filename,
        "storage_path": relative_path.as_posix(),
        "mime_type": file.mimetype,
        "size_bytes": absolute_path.stat().st_size,
    }


def resolve_upload_path(storage_path: str) -> Path:
    root = get_upload_root()
    file_path = (root / storage_path).resolve()

    if not file_path.is_relative_to(root):
        raise ValueError("Путь к файлу выходит за пределы каталога загрузок.")

    return file_path


def delete_upload_file(storage_path: str) -> None:
    file_path = resolve_upload_path(storage_path)

    if file_path.exists() and file_path.is_file():
        file_path.unlink()