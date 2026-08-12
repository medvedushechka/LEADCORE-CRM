from __future__ import annotations

import json
import sqlite3
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from flask import current_app
from sqlalchemy.engine import make_url


@dataclass
class BackupItem:
    filename: str
    path: Path
    size_bytes: int
    created_at: datetime

    @property
    def size_label(self) -> str:
        size = self.size_bytes or 0

        if size >= 1024 * 1024 * 1024:
            return f"{size / (1024 * 1024 * 1024):.2f} GB"

        if size >= 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} MB"

        if size >= 1024:
            return f"{size / 1024:.1f} KB"

        return f"{size} B"


def create_backup() -> BackupItem:
    backup_root = get_backup_root()
    database_path = get_sqlite_database_path()
    upload_root = get_upload_root()

    if not database_path.exists():
        raise ValueError(f"Файл базы данных не найден: {database_path}")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_filename = f"leadcore_backup_{timestamp}.zip"
    backup_path = backup_root / backup_filename
    temp_database_path = backup_root / f".leadcore_database_{timestamp}.sqlite3"

    try:
        create_sqlite_snapshot(
            source_path=database_path,
            target_path=temp_database_path,
        )

        with zipfile.ZipFile(
            backup_path,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=6,
        ) as archive:
            archive.write(
                temp_database_path,
                arcname="database/leadcore.sqlite3",
            )

            add_uploads_to_archive(
                archive=archive,
                upload_root=upload_root,
            )

            archive.writestr(
                "manifest.json",
                json.dumps(
                    {
                        "project": "LeadCore CRM",
                        "created_at": datetime.now().isoformat(timespec="seconds"),
                        "database": "database/leadcore.sqlite3",
                        "uploads": "uploads/",
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
            )
    finally:
        if temp_database_path.exists():
            temp_database_path.unlink()

    return get_backup_item(backup_path)


def list_backups() -> list[BackupItem]:
    backup_root = get_backup_root()

    backups = [
        get_backup_item(path)
        for path in backup_root.glob("*.zip")
        if path.is_file()
    ]

    return sorted(
        backups,
        key=lambda item: item.created_at,
        reverse=True,
    )


def delete_backup(filename: str) -> None:
    backup_path = resolve_backup_path(filename)

    if backup_path.exists() and backup_path.is_file():
        backup_path.unlink()


def resolve_backup_path(filename: str) -> Path:
    backup_root = get_backup_root()
    safe_filename = Path(filename).name

    if not safe_filename.endswith(".zip"):
        raise ValueError("Некорректное имя файла бэкапа.")

    backup_path = (backup_root / safe_filename).resolve()

    if not is_path_inside(backup_path, backup_root):
        raise ValueError("Некорректный путь к бэкапу.")

    return backup_path


def get_backup_item(path: Path) -> BackupItem:
    stat = path.stat()

    return BackupItem(
        filename=path.name,
        path=path,
        size_bytes=stat.st_size,
        created_at=datetime.fromtimestamp(stat.st_mtime),
    )


def get_backup_root() -> Path:
    root = Path(current_app.instance_path).resolve() / "backups"
    root.mkdir(parents=True, exist_ok=True)

    return root


def get_upload_root() -> Path:
    upload_folder = current_app.config.get("UPLOAD_FOLDER")

    if upload_folder:
        return Path(upload_folder).resolve()

    return (Path(current_app.instance_path).resolve() / "uploads").resolve()


def get_sqlite_database_path() -> Path:
    database_uri = current_app.config.get("SQLALCHEMY_DATABASE_URI", "")

    if not database_uri:
        raise ValueError("SQLALCHEMY_DATABASE_URI не настроен.")

    url = make_url(database_uri)

    if not url.drivername.startswith("sqlite"):
        raise ValueError("Автоматический бэкап сейчас поддерживает только SQLite.")

    if not url.database:
        raise ValueError("Не найден путь к SQLite-базе.")

    project_root = Path(current_app.root_path).parent.resolve()
    instance_root = Path(current_app.instance_path).resolve()

    candidates = build_database_path_candidates(
        raw_database_path=url.database,
        project_root=project_root,
        instance_root=instance_root,
    )

    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate.resolve()

    checked_paths = "\n".join(f"- {path}" for path in candidates)

    raise ValueError(
        "Файл базы данных не найден. Проверенные пути:\n"
        f"{checked_paths}"
    )


def build_database_path_candidates(
    raw_database_path: str,
    project_root: Path,
    instance_root: Path,
) -> list[Path]:
    candidates: list[Path] = []

    raw_path = Path(raw_database_path)

    add_candidate(candidates, raw_path)

    if raw_path.is_absolute():
        add_candidate(candidates, raw_path)
    else:
        add_candidate(candidates, project_root / raw_path)
        add_candidate(candidates, instance_root / raw_path)

    database_name = raw_path.name or "leadcore.sqlite3"

    add_candidate(candidates, instance_root / database_name)
    add_candidate(candidates, project_root / "instance" / database_name)
    add_candidate(candidates, project_root / database_name)

    add_candidate(candidates, instance_root / "leadcore.sqlite3")
    add_candidate(candidates, project_root / "instance" / "leadcore.sqlite3")
    add_candidate(candidates, project_root / "leadcore.sqlite3")

    return [path.resolve() for path in candidates]


def add_candidate(candidates: list[Path], path: Path) -> None:
    resolved = path.resolve()

    if resolved not in candidates:
        candidates.append(resolved)


def create_sqlite_snapshot(source_path: Path, target_path: Path) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)

    source_connection = sqlite3.connect(str(source_path))
    target_connection = sqlite3.connect(str(target_path))

    try:
        source_connection.backup(target_connection)
    finally:
        target_connection.close()
        source_connection.close()


def add_uploads_to_archive(
    archive: zipfile.ZipFile,
    upload_root: Path,
) -> None:
    if not upload_root.exists() or not upload_root.is_dir():
        return

    for file_path in upload_root.rglob("*"):
        if not file_path.is_file():
            continue

        relative_path = file_path.relative_to(upload_root)

        archive.write(
            file_path,
            arcname=f"uploads/{relative_path.as_posix()}",
        )


def is_path_inside(path: Path, parent: Path) -> bool:
    path = path.resolve()
    parent = parent.resolve()

    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False