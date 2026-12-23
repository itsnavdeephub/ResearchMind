"""Official Source Validation, SSRF Protection & Archive Security (Step 8 Part 1 & Part 15)."""

from __future__ import annotations

import hashlib
import ipaddress
import mimetypes
import os
import re
import socket
import time
import urllib.robotparser
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

MAX_TEMPLATE_DOWNLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_ZIP_ENTRIES = 250
MAX_ZIP_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB

ALLOWED_EXTENSIONS = {".docx", ".doc", ".tex", ".cls", ".sty", ".bst", ".bib", ".zip", ".pdf", ".html", ".htm"}
ALLOWED_MIME_PREFIXES = (
    "application/pdf",
    "application/zip",
    "application/x-zip-compressed",
    "application/x-latex",
    "application/x-tex",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream",
    "text/plain",
    "text/x-tex",
    "text/html",
)

TRUSTED_PUBLISHER_DOMAINS: dict[str, set[str]] = {
    "ieee": {
        "ieee.org",
        "ieeeauthorcenter.ieee.org",
        "journals.ieeeauthorcenter.ieee.org",
        "conferences.ieeeauthorcenter.ieee.org",
        "ieeexplore.ieee.org",
        "template-selector.ieee.org",
        "ctan.org",
        "mirrors.ctan.org",
    },
    "elsevier": {
        "elsevier.com",
        "www.elsevier.com",
        "sciencedirect.com",
        "www.sciencedirect.com",
        "ctan.org",
        "mirrors.ctan.org",
    },
    "springer": {
        "springer.com",
        "www.springer.com",
        "springernature.com",
        "www.springernature.com",
        "link.springer.com",
        "resource-cms.springernature.com",
        "media.springernature.com",
        "ctan.org",
        "mirrors.ctan.org",
    },
    "wiley": {
        "wiley.com",
        "www.wiley.com",
        "authorservices.wiley.com",
        "onlinelibrary.wiley.com",
        "ctan.org",
        "mirrors.ctan.org",
    },
    "generic": set(),
}

# Permitted official template repository domains ONLY when linked from an official publisher/journal page
TRUSTED_LINKED_REPO_DOMAINS = {
    "ctan.org",
    "mirrors.ctan.org",
    "www.overleaf.com",
    "overleaf.com",
    "github.com",
    "raw.githubusercontent.com",
}

_LAST_REQUEST_BY_HOST: dict[str, float] = {}
RATE_LIMIT_MIN_INTERVAL_SECONDS = 0.25


def sanitize_filename(filename: str, fallback: str = "template_file") -> str:
    """Produce a safe filesystem basename preventing path traversal or shell characters."""
    base = Path(filename or fallback).name
    clean = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return clean or fallback


def compute_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_docx_bytes(data: bytes) -> bytes:
    """Normalizes transitional ECMA/ISO OpenXML namespaces (e.g. from legacy IEEE Word templates)
    to standard schemas.openxmlformats.org so python-docx can open and manipulate them."""
    if not data or not data.startswith(b"PK"):
        return data
    try:
        import io
        in_buf = io.BytesIO(data)
        out_buf = io.BytesIO()
        has_purl = False
        with zipfile.ZipFile(in_buf, "r") as zin:
            with zipfile.ZipFile(out_buf, "w", compression=zipfile.ZIP_DEFLATED) as zout:
                for item in zin.infolist():
                    content = zin.read(item.filename)
                    if item.filename.endswith((".xml", ".rels")):
                        if b"purl.oclc.org/ooxml" in content:
                            has_purl = True
                            content = content.replace(b"http://purl.oclc.org/ooxml/officeDocument/", b"http://schemas.openxmlformats.org/officeDocument/2006/")
                            content = content.replace(b"http://purl.oclc.org/ooxml/wordprocessingml/", b"http://schemas.openxmlformats.org/wordprocessingml/2006/")
                            content = content.replace(b"http://purl.oclc.org/ooxml/drawingml/", b"http://schemas.openxmlformats.org/drawingml/2006/")
                            content = content.replace(b"http://purl.oclc.org/ooxml/package/", b"http://schemas.openxmlformats.org/package/2006/")
                            content = content.replace(b"http://purl.oclc.org/ooxml/", b"http://schemas.openxmlformats.org/")
                    zout.writestr(item.filename, content)
        return out_buf.getvalue() if has_purl else data
    except Exception:
        return data



def is_ip_unsafe(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Reject loopback, private, link-local, multicast, reserved, or unspecified IPs."""
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_safe_https_url(url: str, resolve_dns: bool = True) -> tuple[bool, str]:
    """Validate URL is strict HTTPS and free of internal-network / SSRF targets."""
    if not url or not isinstance(url, str):
        return False, "Empty or invalid URL."

    parsed = urlparse(url.strip())
    if parsed.scheme.lower() != "https":
        return False, f"Only HTTPS URLs are permitted (got '{parsed.scheme or 'none'}')."

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        return False, "URL missing valid hostname."

    blocked_hosts = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal", "169.254.169.254"}
    if hostname in blocked_hosts or hostname.endswith((".local", ".internal", ".localhost")):
        return False, f"Blocked internal/local hostname '{hostname}' (SSRF protection)."

    # Direct IP literal check
    try:
        ip_lit = ipaddress.ip_address(hostname.strip("[]"))
        if is_ip_unsafe(ip_lit):
            return False, f"Blocked private/loopback IP address '{hostname}' (SSRF protection)."
        return True, "OK"
    except ValueError:
        pass

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, parsed.port or 443, proto=socket.IPPROTO_TCP)
            for info in infos:
                ip_str = info[4][0]
                ip_obj = ipaddress.ip_address(ip_str.split("%")[0])
                if is_ip_unsafe(ip_obj):
                    return False, f"Hostname '{hostname}' resolved to unsafe internal IP '{ip_str}'."
        except socket.gaierror:
            # Allow unresolved hostnames to proceed to HTTP client only if domain validation passes,
            # where connection/timeout handles reachability cleanly (supports mocked tests offline).
            pass

    return True, "OK"


def is_domain_match(hostname: str, allowed_domains: set[str]) -> bool:
    """Check exact or subdomain match safely (evil-ieee.org will NEVER match ieee.org)."""
    h = hostname.lower().rstrip(".")
    for dom in allowed_domains:
        d = dom.lower().rstrip(".")
        if h == d or h.endswith("." + d):
            return True
    return False


def validate_official_source(
    url: str,
    publisher_id: str,
    official_journal_url: str = "",
    linked_from_official_page: bool = False,
    resolve_dns: bool = True,
) -> dict[str, Any]:
    """Verify URL security (HTTPS + SSRF) AND publisher/journal domain trustworthiness."""
    safe_ok, safe_reason = validate_safe_https_url(url, resolve_dns=resolve_dns)
    if not safe_ok:
        return {
            "allowed": False,
            "verification_status": "Source Requires Review",
            "reason": safe_reason,
            "domain": (urlparse(url).hostname or "").lower(),
        }

    hostname = (urlparse(url).hostname or "").lower()
    pid = (publisher_id or "generic").lower()
    allowed = set(TRUSTED_PUBLISHER_DOMAINS.get(pid, set()))

    if official_journal_url:
        oj_host = (urlparse(official_journal_url).hostname or "").lower()
        if oj_host:
            allowed.add(oj_host)

    if is_domain_match(hostname, allowed):
        return {
            "allowed": True,
            "verification_status": "Official Source Verified",
            "reason": f"Domain '{hostname}' belongs to verified publisher/journal allowlist.",
            "domain": hostname,
        }

    if linked_from_official_page and is_domain_match(hostname, TRUSTED_LINKED_REPO_DOMAINS):
        return {
            "allowed": True,
            "verification_status": "Official Domain, File Unverified",
            "reason": f"Repository domain '{hostname}' was linked directly from an official publisher page.",
            "domain": hostname,
        }

    return {
        "allowed": False,
        "verification_status": "Source Requires Review",
        "reason": f"Domain '{hostname}' is not an official allowlisted domain for publisher '{pid}'. Never mark unverified domains as official.",
        "domain": hostname,
    }


def validate_mime_and_extension(filename: str, content_type: str | None) -> tuple[bool, str]:
    """Validate file extension and MIME type safely."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file extension '{ext}'."
    if content_type:
        ct_clean = content_type.split(";", 1)[0].strip().lower()
        if ct_clean and not any(ct_clean.startswith(pref) for pref in ALLOWED_MIME_PREFIXES):
            return False, f"Disallowed MIME type '{ct_clean}'."
    return True, "OK"


def validate_zip_archive(zip_path: Path) -> dict[str, Any]:
    """Inspect ZIP archive against Zip-Slip path traversal, symlinks, and decompression bombs."""
    if not zipfile.is_zipfile(zip_path):
        return {"valid": False, "reason": "Uploaded/downloaded file is not a valid ZIP archive."}

    total_uncompressed = 0
    suspicious_files: list[str] = []
    entries: list[str] = []

    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            return {"valid": False, "reason": f"ZIP exceeds max allowed entry count ({MAX_ZIP_ENTRIES})."}

        for info in infos:
            fname = info.filename
            # Reject directory traversal or absolute paths
            if fname.startswith("/") or "\\" in fname or ".." in Path(fname).parts:
                return {"valid": False, "reason": f"Blocked unsafe ZIP entry path '{fname}' (path traversal protection)."}

            # Reject symlinks inside ZIP (Unix external_attr S_IFLNK = 0o120000)
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                return {"valid": False, "reason": f"Blocked symlink entry '{fname}' inside ZIP archive."}

            total_uncompressed += info.file_size
            if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                return {"valid": False, "reason": f"ZIP uncompressed content exceeds {MAX_ZIP_UNCOMPRESSED_BYTES} byte limit."}

            low = fname.lower()
            if low.endswith((".exe", ".sh", ".bat", ".ps1", ".js", ".py", "vbaproject.bin")):
                suspicious_files.append(fname)
            entries.append(fname)

    if suspicious_files:
        return {
            "valid": False,
            "reason": f"Archive contains potentially executable/macro files blocked for safety: {suspicious_files[:5]}",
        }

    return {"valid": True, "entry_count": len(entries), "entries": entries, "total_bytes": total_uncompressed}


def check_robots_txt_allowed(url: str, fetcher_func=None) -> bool:
    """Conservatively check robots.txt when checking live external domains."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    try:
        if fetcher_func is not None:
            text = fetcher_func(robots_url)
            if text is None:
                return True
            rp.parse(text.splitlines())
            return rp.can_fetch("ResearchMindBot", url)
    except Exception:
        return True
    return True


def enforce_rate_limit(url: str) -> None:
    """Apply polite minimum per-host request delay."""
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return
    now = time.monotonic()
    last = _LAST_REQUEST_BY_HOST.get(host, 0.0)
    delta = now - last
    if delta < RATE_LIMIT_MIN_INTERVAL_SECONDS:
        time.sleep(RATE_LIMIT_MIN_INTERVAL_SECONDS - delta)
    _LAST_REQUEST_BY_HOST[host] = time.monotonic()
