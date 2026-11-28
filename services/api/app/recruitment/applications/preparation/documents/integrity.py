"""Document file integrity, SHA-256 hashing, format, and corruption checks."""

from __future__ import annotations

import hashlib
import os
from typing import Any, Optional
from app.recruitment.applications.preparation.contracts import DocumentValidationStatus


class DocumentIntegrityValidator:
    """Verifies file existence, SHA-256 hashes, size limits, and format integrity."""

    MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB

    def compute_sha256(self, file_path: str) -> Optional[str]:
        if not os.path.exists(file_path):
            return None
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    def validate_document(
        self, file_path: Optional[str], expected_format: str, expected_hash: Optional[str] = None
    ) -> tuple[DocumentValidationStatus, Optional[str], Optional[str], int]:
        """Validates artifact on disk.
        
        Returns (status, message, actual_hash, size_bytes).
        """
        if not file_path or not os.path.exists(file_path):
            return DocumentValidationStatus.MISSING, f"Artifact file '{file_path}' does not exist on disk.", None, 0

        size = os.path.getsize(file_path)
        if size == 0:
            return DocumentValidationStatus.CORRUPT, "Artifact file is empty (0 bytes).", None, 0

        if size > self.MAX_FILE_SIZE_BYTES:
            return DocumentValidationStatus.SIZE_EXCEEDED, f"Artifact size ({size} bytes) exceeds limit ({self.MAX_FILE_SIZE_BYTES} bytes).", None, size

        actual_hash = self.compute_sha256(file_path)

        if expected_hash and actual_hash != expected_hash:
            return DocumentValidationStatus.CORRUPT, f"Hash mismatch: expected {expected_hash}, got {actual_hash}.", actual_hash, size

        ext = os.path.splitext(file_path)[1].lstrip(".").lower()
        if expected_format and ext != expected_format.lower():
            return DocumentValidationStatus.VALID, f"Format warning: file extension is .{ext}, expected .{expected_format}.", actual_hash, size

        return DocumentValidationStatus.VALID, "Document passed all integrity checks.", actual_hash, size


document_integrity_validator = DocumentIntegrityValidator()
