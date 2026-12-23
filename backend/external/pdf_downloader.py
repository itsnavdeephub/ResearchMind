from pathlib import Path
import hashlib
import requests
import re
from urllib.parse import urlparse


class PDFDownloader:

    def __init__(
        self,
        output_dir: str = "data/external/pdfs"
    ):
        self.output_dir = Path(
            output_dir
        )

        self.output_dir.mkdir(
            parents=True,
            exist_ok=True
        )
        self.last_error = None

    # ---------------------------------
    # Generate safe filename
    # ---------------------------------

    def make_filename(
        self,
        paper: dict
    ):
        identity = (
            paper.get("doi")
            or
            paper.get("arxiv_id")
            or
            paper.get("openalex_id")
            or
            paper.get("title")
            or
            "paper"
        )

        identity = str(
            identity
        )

        digest = hashlib.sha256(
            identity.encode(
                "utf-8"
            )
        ).hexdigest()[:16]

        return (
            f"{digest}.pdf"
        )

    # ---------------------------------
    # Resolve PDF URL
    # ---------------------------------

    def resolve_pdf_url(self, paper: dict):
        pdf_url = paper.get("pdf_url")

        if pdf_url:
            return pdf_url

        paper_url = (
            paper.get("paper_url")
            or paper.get("landing_page")
        )

        if not paper_url:
            return None

        # Resolve arXiv abstract pages to their PDF URLs.
        if "arxiv.org/" in paper_url.lower():
            arxiv_id = paper.get("arxiv_id")

            if not arxiv_id:
                match = re.search(
                    r"arxiv\.org/(?:abs|pdf)/([^/?#]+)",
                    paper_url,
                    re.IGNORECASE,
                )
                if match:
                    arxiv_id = match.group(1).removesuffix(".pdf")

            if arxiv_id:
                return f"https://arxiv.org/pdf/{arxiv_id}.pdf"

        # Existing Zenodo repository fallback.
        try:
            response = requests.get(
                paper_url,
                timeout=30,
                allow_redirects=True,
                headers={"User-Agent": "ResearchMind/1.0"},
            )
            response.raise_for_status()

            final_url = response.url

            if "zenodo.org/records/" not in final_url:
                return None

            record_id = final_url.rstrip("/").split("/")[-1]
            api_url = f"https://zenodo.org/api/records/{record_id}"

            api_response = requests.get(
                api_url,
                timeout=30,
                headers={"User-Agent": "ResearchMind/1.0"},
            )
            api_response.raise_for_status()

            record = api_response.json()

            for file_info in record.get("files", []):
                key = file_info.get("key", "")
                file_url = file_info.get("links", {}).get("self")

                if key.lower().endswith(".pdf") and file_url:
                    return file_url

        except requests.RequestException as exc:
            print("Repository PDF resolution failed:", str(exc))

        return None


    # ---------------------------------
    # Download PDF
    # ---------------------------------

    def download(
        self,
        paper: dict
    ):
        self.last_error = None

        pdf_url = self.resolve_pdf_url(
            paper
        )

        if not pdf_url:
            print(
                "\nNo PDF URL available:"
            )

            print(
                paper.get(
                    "title"
                )
            )

            self.last_error = {
                "type": "no_url",
                "message": "No direct PDF URL was provided by external metadata sources.",
            }
            return None

        domain = ""
        try:
            domain = urlparse(pdf_url).netloc
        except Exception:
            pass

        filename = (
            self.make_filename(
                paper
            )
        )

        output_path = (
            self.output_dir
            / filename
        )

        # Already downloaded - verify it is a valid PDF (not an HTML error/challenge)
        if output_path.exists():
            try:
                with open(output_path, "rb") as test_f:
                    header = test_f.read(16)
                if header.startswith(b"%PDF-"):
                    print("\nPDF already downloaded:", output_path)
                    return str(output_path)
                else:
                    print(f"\nCached file {output_path} is not a valid PDF. Removing.")
                    output_path.unlink(missing_ok=True)
            except Exception:
                output_path.unlink(missing_ok=True)

        print("\nDownloading:")
        print(paper.get("title"))
        print("URL:", pdf_url)

        try:
            response = requests.get(
                pdf_url,
                timeout=60,
                stream=True,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/124.0.0.0 Safari/537.36 ResearchMind/1.0"
                    ),
                    "Accept": "application/pdf,application/xhtml+xml,text/html;q=0.9,*/*;q=0.8",
                },
            )

            # Detect anti-bot challenges (Cloudflare Turnstile, CAPTCHA, or HTTP 403)
            cf_challenge = (
                response.headers.get("cf-mitigated") == "challenge"
                or response.status_code == 403
            )
            if not cf_challenge and response.status_code == 200:
                first_few_kb = response.raw.peek(2048) if hasattr(response.raw, "peek") else b""
                if b"challenges.cloudflare.com" in first_few_kb or b"Client Challenge" in first_few_kb:
                    cf_challenge = True

            if cf_challenge:
                self.last_error = {
                    "type": "challenge_blocked",
                    "domain": domain,
                    "message": (
                        f"The publisher ({domain}) protects downloads with an automated anti-bot check (Cloudflare). "
                        "Please click 'View PDF' above to open and save the PDF in your browser, then upload it using the paperclip button."
                    ),
                }
                print(f"[PDFDownloader] Anti-bot challenge detected from {domain}")
                return None

            response.raise_for_status()

            content_type = (
                response.headers
                .get(
                    "Content-Type",
                    ""
                )
                .lower()
            )

            if "html" in content_type:
                self.last_error = {
                    "type": "html_returned",
                    "domain": domain,
                    "message": (
                        f"The publisher ({domain}) returned a web page instead of a direct PDF. "
                        "Click 'View PDF' or 'Open paper' to access the PDF in your browser."
                    ),
                }
                print(f"URL returned HTML ({content_type}) instead of PDF: {pdf_url}")
                return None

            # Stream into file and verify initial bytes contain %PDF-
            first_chunk = True
            with open(
                output_path,
                "wb"
            ) as f:
                for chunk in response.iter_content(
                    chunk_size=1024 * 1024
                ):
                    if not chunk:
                        continue
                    if first_chunk:
                        if not chunk.startswith(b"%PDF-") and b"%PDF-" not in chunk[:1024]:
                            self.last_error = {
                                "type": "invalid_magic_bytes",
                                "domain": domain,
                                "message": f"Downloaded content from {domain} is not a valid PDF document.",
                            }
                            print(f"Downloaded content is not a PDF (header: {chunk[:30]!r}). Aborting.")
                            f.close()
                            output_path.unlink(missing_ok=True)
                            return None
                        first_chunk = False
                    f.write(
                        chunk
                    )

            if first_chunk or output_path.stat().st_size < 1000:
                output_path.unlink(missing_ok=True)
                return None

            print(
                "Downloaded:"
            )

            print(
                output_path
            )

            return str(
                output_path
            )

        except requests.HTTPError as e:
            status = getattr(e.response, "status_code", 0)
            if status in (401, 403):
                self.last_error = {
                    "type": "challenge_blocked",
                    "domain": domain,
                    "message": (
                        f"Access was restricted by {domain} (HTTP {status}). "
                        "Click 'View PDF' above to open and save it in your browser, then upload it using the paperclip button."
                    ),
                }
            else:
                self.last_error = {
                    "type": "http_error",
                    "domain": domain,
                    "message": f"Download from {domain} failed (HTTP {status}).",
                }
            print("\nDownload failed:", str(e))
            output_path.unlink(missing_ok=True)
            return None

        except requests.RequestException as e:
            self.last_error = {
                "type": "network_error",
                "domain": domain,
                "message": f"Download connection failed: {str(e)}",
            }
            print(
                "\nDownload failed:"
            )

            print(
                str(e)
            )

            output_path.unlink(missing_ok=True)
            return None