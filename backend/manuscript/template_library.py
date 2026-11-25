"""Journal Template Library & Manual Researcher Upload Manager (Step 8 Parts 3 & 4)."""

from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path
from typing import Any

from backend.manuscript.journal_models import now_iso
from backend.manuscript.journal_retrieval.guideline_extractor import GuidelineExtractor
from backend.manuscript.journal_retrieval.source_validator import (
    MAX_TEMPLATE_DOWNLOAD_BYTES,
    compute_sha256_bytes,
    normalize_docx_bytes,
    sanitize_filename,
    validate_mime_and_extension,
    validate_zip_archive,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TEMPLATES_ROOT = PROJECT_ROOT / "backend" / "manuscript" / "journal_templates"

SCRIPT_HAZARD_PATTERNS = (
    b"\\write18",
    b"\\immediate\\write18",
    b"<script",
    b"powershell",
)


class TemplateLibrary:
    """Versioned, checksum-deduplicated local library for official & manually uploaded templates."""

    def __init__(self, root_dir: Path = DEFAULT_TEMPLATES_ROOT):
        self.root_dir = Path(root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.index_file = self.root_dir / "library_index.json"
        self._load_index()

    def _load_index(self) -> None:
        if self.index_file.is_file():
            try:
                self._index: dict[str, dict[str, Any]] = json.loads(self.index_file.read_text(encoding="utf-8"))
                return
            except Exception:
                pass
        self._index = {}
        for pub in ("ieee", "elsevier", "springer", "wiley", "generic"):
            (self.root_dir / pub).mkdir(parents=True, exist_ok=True)
        self._save_index()

    def _save_index(self) -> None:
        self.index_file.write_text(json.dumps(self._index, indent=2, ensure_ascii=False), encoding="utf-8")

    def _journal_dir(self, publisher_id: str, journal_id: str) -> Path:
        pid = re.sub(r"[^a-z0-9_-]+", "_", (publisher_id or "generic").lower()).strip("_") or "generic"
        jid = re.sub(r"[^a-z0-9_-]+", "_", (journal_id or "default").lower()).strip("_") or "default"
        d = self.root_dir / pid / jid
        d.mkdir(parents=True, exist_ok=True)
        (d / "versions").mkdir(parents=True, exist_ok=True)
        return d

    def save_template_bytes(
        self,
        publisher_id: str,
        journal_id: str,
        filename: str,
        raw_bytes: bytes,
        source_type: str,  # "official_retrieved" | "manual_researcher_upload"
        verification_status: str,
        source_url: str | None = None,
        mime_type: str = "",
        template_version: str = "",
        license_info: str = "",
        template_format: str = "",
    ) -> dict[str, Any]:
        """Store template file with SHA-256 duplicate detection, versioning, and guideline metadata."""
        if len(raw_bytes) > MAX_TEMPLATE_DOWNLOAD_BYTES:
            raise ValueError(f"Template exceeds maximum allowed size ({MAX_TEMPLATE_DOWNLOAD_BYTES} bytes).")

        clean_name = sanitize_filename(filename, fallback="template.bin")
        ext = Path(clean_name).suffix.lower()
        if ext == ".docx":
            raw_bytes = normalize_docx_bytes(raw_bytes)
        fmt = template_format or ext.lstrip(".") or "unknown"
        checksum = compute_sha256_bytes(raw_bytes)

        # Duplicate detection: if exact publisher+journal+checksum already stored, reuse existing template_id
        for existing in self._index.values():
            if (
                existing.get("publisher_id") == publisher_id
                and existing.get("journal_id") == journal_id
                and existing.get("checksum_sha256") == checksum
                and Path(existing.get("file_path", "")).is_file()
            ):
                existing["duplicate_detected"] = True
                existing["last_checked"] = now_iso()
                self._save_index()
                return existing

        jdir = self._journal_dir(publisher_id, journal_id)
        template_id = f"tpl_{uuid.uuid4().hex[:8]}"

        # Determine if an existing template of same publisher+journal+format exists for version incrementing
        prior_versions: list[dict[str, Any]] = []
        prior_tid = None
        for tid, trec in self._index.items():
            if trec.get("publisher_id") == publisher_id and trec.get("journal_id") == journal_id and trec.get("template_format") == fmt:
                prior_tid = tid
                prior_versions = list(trec.get("versions") or [])
                break

        version_num = len(prior_versions) + 1
        version_tag = template_version.strip() or f"v{version_num}"
        archived_path = jdir / "versions" / f"v{version_num}_{clean_name}"
        archived_path.write_bytes(raw_bytes)

        # Validate ZIP safety without executing any content
        if ext == ".zip":
            zcheck = validate_zip_archive(archived_path)
            if not zcheck["valid"]:
                archived_path.unlink(missing_ok=True)
                raise ValueError(zcheck["reason"])

        # Canonical filename inside journal_templates/{publisher}/{journal_id}/
        if ext == ".docx":
            canonical_name = "template.docx"
        elif ext == ".tex":
            canonical_name = "template.tex"
        elif ext == ".pdf":
            canonical_name = "guidelines.pdf"
        else:
            canonical_name = clean_name

        canonical_path = jdir / canonical_name
        shutil.copy2(archived_path, canonical_path)

        # Basic script/shell-escape scan (never executes)
        hazards_found = [pat.decode("latin1") for pat in SCRIPT_HAZARD_PATTERNS if pat in raw_bytes.lower()]

        prior_versions.append({
            "version_number": version_num,
            "version_tag": version_tag,
            "checksum_sha256": checksum,
            "file_path": str(archived_path),
            "stored_at": now_iso(),
            "source_url": source_url,
            "source_type": source_type,
        })

        # Extract guidelines cleanly from saved file
        extracted = self.extract_guidelines_from_file(canonical_path, source_url=source_url)

        record = {
            "template_id": prior_tid or template_id,
            "publisher_id": publisher_id,
            "journal_id": journal_id,
            "original_filename": clean_name,
            "file_path": str(canonical_path),
            "template_format": fmt,
            "mime_type": mime_type or f"application/{fmt}",
            "size_bytes": len(raw_bytes),
            "checksum_sha256": checksum,
            "source_type": source_type,
            "is_official": source_type == "official_retrieved" and verification_status == "Official Source Verified",
            "verification_status": verification_status,
            "source_url": source_url,
            "template_version": version_tag,
            "license_info": license_info,
            "security_hazards_detected": hazards_found,
            "duplicate_detected": False,
            "versions": prior_versions,
            "extracted_guidelines": extracted,
            "created_at": now_iso(),
            "last_checked": now_iso(),
        }

        # Persist metadata.json and guidelines.json per Part 3
        (jdir / "metadata.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        (jdir / "guidelines.json").write_text(json.dumps(extracted, indent=2, ensure_ascii=False), encoding="utf-8")

        self._index[record["template_id"]] = record
        self._save_index()
        return record

    def upload_manual_template(
        self,
        publisher_id: str,
        journal_id: str,
        filename: str,
        raw_bytes: bytes,
        content_type: str | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        """Validate, scan, store, and label researcher-uploaded templates separately from official sources."""
        ok, reason = validate_mime_and_extension(filename, content_type)
        if not ok:
            raise ValueError(reason)

        # Verify magic bytes match extension cleanly for binary formats
        ext = Path(filename).suffix.lower()
        if ext in (".docx", ".zip") and not raw_bytes.startswith(b"PK"):
            raise ValueError(f"Invalid file signature for '{ext}': file does not appear to be a valid Office/ZIP archive.")
        if ext == ".pdf" and not raw_bytes.lstrip().startswith(b"%PDF"):
            raise ValueError("Invalid PDF signature: file does not start with %PDF.")

        rec = self.save_template_bytes(
            publisher_id=publisher_id or "generic",
            journal_id=journal_id or "custom-upload",
            filename=filename,
            raw_bytes=raw_bytes,
            source_type="manual_researcher_upload",
            verification_status="Source Requires Review",
            source_url=None,
            mime_type=content_type or "",
            license_info=notes or "Researcher-provided file; not automatically verified as official.",
        )
        return rec

    @staticmethod
    def extract_guidelines_from_file(file_path: Path, source_url: str | None = None) -> dict[str, Any]:
        """Run format-appropriate GuidelineExtractor cleanly without executing files."""
        ext = file_path.suffix.lower()
        try:
            if ext == ".pdf":
                return GuidelineExtractor.extract_from_pdf(file_path, source_url=source_url)
            if ext == ".docx":
                try:
                    raw_b = file_path.read_bytes()
                    norm_b = normalize_docx_bytes(raw_b)
                    if norm_b != raw_b:
                        file_path.write_bytes(norm_b)
                except Exception:
                    pass
                return GuidelineExtractor.extract_from_docx(file_path, source_url=source_url)
            if ext in (".tex", ".cls", ".sty"):
                return GuidelineExtractor.extract_from_latex(file_path, source_url=source_url)
            if ext in (".html", ".htm"):
                return GuidelineExtractor.extract_from_html(
                    file_path.read_text(encoding="utf-8", errors="ignore"),
                    source_url=source_url or str(file_path.name),
                )
        except Exception as exc:
            return {"formatting_requirements": {}, "provenance": [], "extraction_error": str(exc)}
        return {"formatting_requirements": {}, "provenance": [], "extracted_text_length": 0}

    def list_templates(self) -> list[dict[str, Any]]:
        return list(self._index.values())

    def get_template(self, template_id: str) -> dict[str, Any] | None:
        return self._index.get(template_id)

    def get_versions(self, template_id: str) -> list[dict[str, Any]]:
        rec = self._index.get(template_id)
        return list(rec.get("versions") or []) if rec else []

    def validate_template(self, template_id: str) -> dict[str, Any]:
        rec = self._index.get(template_id)
        if not rec:
            raise ValueError(f"Template '{template_id}' not found.")
        fpath = Path(rec.get("file_path", ""))
        exists = fpath.is_file()
        checksum_ok = exists and compute_sha256_bytes(fpath.read_bytes()) == rec.get("checksum_sha256")
        hazards = rec.get("security_hazards_detected") or []
        return {
            "template_id": template_id,
            "file_exists": exists,
            "checksum_valid": checksum_ok,
            "security_clean": len(hazards) == 0,
            "hazards": hazards,
            "is_official": rec.get("is_official", False),
            "verification_status": rec.get("verification_status"),
        }

    def delete_template(self, template_id: str) -> bool:
        rec = self._index.pop(template_id, None)
        if not rec:
            return False
        fpath = Path(rec.get("file_path", ""))
        if fpath.is_file():
            fpath.unlink(missing_ok=True)
        self._save_index()
        return True
