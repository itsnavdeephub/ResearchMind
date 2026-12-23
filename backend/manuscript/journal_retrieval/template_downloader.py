"""Safe Bounded HTTP Downloader for Official Publisher Templates & Guidelines (Step 8 Part 1 & Part 15)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import requests

from backend.manuscript.journal_models import now_iso
from backend.manuscript.journal_retrieval.source_validator import (
    MAX_TEMPLATE_DOWNLOAD_BYTES,
    compute_sha256_bytes,
    enforce_rate_limit,
    sanitize_filename,
    validate_mime_and_extension,
    validate_official_source,
)

logger = logging.getLogger(__name__)
REQUEST_TIMEOUT_SECONDS = 15
MAX_REDIRECT_HOPS = 4


class SafeTemplateDownloader:
    """Downloads HTML guidelines and template binaries with SSRF, size, redirect, and MIME guards."""

    def __init__(self, resolve_dns: bool = True, timeout: int = REQUEST_TIMEOUT_SECONDS):
        self.resolve_dns = resolve_dns
        self.timeout = timeout

    def fetch_url_safely(
        self,
        url: str,
        publisher_id: str,
        official_journal_url: str = "",
        linked_from_official_page: bool = False,
        expected_binary: bool = False,
    ) -> dict[str, Any]:
        """Fetch an HTTPS resource verifying every redirect hop cleanly."""
        current_url = url
        hops = 0

        while hops <= MAX_REDIRECT_HOPS:
            src_check = validate_official_source(
                current_url,
                publisher_id=publisher_id,
                official_journal_url=official_journal_url,
                linked_from_official_page=linked_from_official_page,
                resolve_dns=self.resolve_dns,
            )
            if not src_check["allowed"]:
                return {
                    "ok": False,
                    "status": src_check["verification_status"],
                    "reason": src_check["reason"],
                    "source_url": current_url,
                    "domain": src_check["domain"],
                }

            enforce_rate_limit(current_url)
            try:
                resp = requests.get(
                    current_url,
                    timeout=self.timeout,
                    allow_redirects=False,
                    headers={"User-Agent": "ResearchMind-AcademicAssistant/1.0 (+https://researchmind.local)"},
                    stream=True,
                )
            except requests.exceptions.Timeout:
                return {
                    "ok": False,
                    "status": "Retrieval Failed",
                    "reason": f"Download timed out after {self.timeout}s for {current_url}.",
                    "source_url": current_url,
                    "domain": src_check["domain"],
                }
            except Exception as exc:
                return {
                    "ok": False,
                    "status": "Retrieval Failed",
                    "reason": f"Network/HTTP retrieval error: {exc}",
                    "source_url": current_url,
                    "domain": src_check["domain"],
                }

            # Handle redirects explicitly so each hop passes SSRF & official domain checks
            if resp.status_code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("Location")
                if not loc:
                    return {
                        "ok": False,
                        "status": "Retrieval Failed",
                        "reason": f"Redirect status {resp.status_code} missing Location header.",
                        "source_url": current_url,
                        "domain": src_check["domain"],
                    }
                current_url = urljoin(current_url, loc)
                hops += 1
                continue

            # Detect auth / paywall / CAPTCHA gates and STOP without bypassing
            if resp.status_code in (401, 403, 429):
                return {
                    "ok": False,
                    "status": "Source Requires Review",
                    "reason": f"Publisher returned HTTP {resp.status_code} (access restriction or rate limit). Access control not bypassed.",
                    "source_url": current_url,
                    "domain": src_check["domain"],
                }

            if not resp.ok:
                return {
                    "ok": False,
                    "status": "Retrieval Failed",
                    "reason": f"HTTP {resp.status_code} while retrieving {current_url}.",
                    "source_url": current_url,
                    "domain": src_check["domain"],
                }

            # Stream content respecting MAX_TEMPLATE_DOWNLOAD_BYTES
            chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                total += len(chunk)
                if total > MAX_TEMPLATE_DOWNLOAD_BYTES:
                    return {
                        "ok": False,
                        "status": "Retrieval Failed",
                        "reason": f"Download exceeded {MAX_TEMPLATE_DOWNLOAD_BYTES} byte safety limit.",
                        "source_url": current_url,
                        "domain": src_check["domain"],
                    }
                chunks.append(chunk)

            raw_bytes = b"".join(chunks)
            ctype = (resp.headers.get("Content-Type") or "").split(";", 1)[0].strip()

            # Check anti-bot / CAPTCHA pages gracefully
            if not expected_binary and b"captcha" in raw_bytes[:8000].lower():
                return {
                    "ok": False,
                    "status": "Source Requires Review",
                    "reason": "Anti-bot / CAPTCHA challenge detected on target page; stopped per access policy.",
                    "source_url": current_url,
                    "domain": src_check["domain"],
                }

            filename = sanitize_filename(Path(current_url.split("?", 1)[0]).name or "index.html")
            if expected_binary:
                mime_ok, mime_reason = validate_mime_and_extension(filename, ctype)
                if not mime_ok:
                    return {
                        "ok": False,
                        "status": "Source Requires Review",
                        "reason": mime_reason,
                        "source_url": current_url,
                        "domain": src_check["domain"],
                    }

            return {
                "ok": True,
                "status": src_check["verification_status"],
                "source_url": current_url,
                "domain": src_check["domain"],
                "retrieved_at": now_iso(),
                "filename": filename,
                "mime_type": ctype or ("application/octet-stream" if expected_binary else "text/html"),
                "checksum_sha256": compute_sha256_bytes(raw_bytes),
                "content_bytes": raw_bytes,
            }

        return {
            "ok": False,
            "status": "Retrieval Failed",
            "reason": f"Exceeded maximum redirect limit ({MAX_REDIRECT_HOPS}).",
            "source_url": current_url,
            "domain": "",
        }
