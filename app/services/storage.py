import hashlib
import re
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings


@dataclass(frozen=True)
class StoredBlob:
    path: Path
    content_hash: str
    filename: str


class BlobStorage:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.settings.storage_dir.mkdir(parents=True, exist_ok=True)

    def save_pdf_bytes(self, filename: str, content: bytes) -> StoredBlob:
        safe_name = self._safe_filename(filename)
        content_hash = hashlib.sha256(content).hexdigest()
        stored_name = f"{uuid.uuid4()}_{safe_name}"
        path = self.settings.storage_dir / stored_name
        path.write_bytes(content)
        return StoredBlob(path=path, content_hash=content_hash, filename=safe_name)

    def import_pdf_path(self, path: Path) -> StoredBlob:
        content = path.read_bytes()
        blob = self.save_pdf_bytes(path.name, content)
        return blob

    def copy_existing_pdf(self, source: Path, destination_name: str | None = None) -> StoredBlob:
        safe_name = self._safe_filename(destination_name or source.name)
        content_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        stored_name = f"{uuid.uuid4()}_{safe_name}"
        destination = self.settings.storage_dir / stored_name
        shutil.copyfile(source, destination)
        return StoredBlob(path=destination, content_hash=content_hash, filename=safe_name)

    @staticmethod
    def _safe_filename(filename: str) -> str:
        name = Path(filename).name
        name = re.sub(r"[^A-Za-z0-9_. -]+", "_", name).strip()
        return name or "uploaded.pdf"

