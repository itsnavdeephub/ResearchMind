from pathlib import Path
import hashlib
import requests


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

    def resolve_pdf_url(
        self,
        paper: dict
    ):
        pdf_url = paper.get(
            "pdf_url"
        )

        if pdf_url:
            return pdf_url

        paper_url = (
            paper.get("paper_url")
            or
            paper.get("landing_page")
        )

        if not paper_url:
            return None

        # Currently support Zenodo repository fallback.
        try:
            response = requests.get(
                paper_url,
                timeout=30,
                allow_redirects=True,
                headers={
                    "User-Agent":
                    "ResearchMind/1.0"
                }
            )

            response.raise_for_status()

            final_url = response.url

            if "zenodo.org/records/" not in final_url:
                return None

            record_id = (
                final_url
                .rstrip("/")
                .split("/")[-1]
            )

            api_url = (
                f"https://zenodo.org/api/records/"
                f"{record_id}"
            )

            api_response = requests.get(
                api_url,
                timeout=30,
                headers={
                    "User-Agent":
                    "ResearchMind/1.0"
                }
            )

            api_response.raise_for_status()

            record = api_response.json()

            for file_info in record.get(
                "files",
                []
            ):
                key = file_info.get(
                    "key",
                    ""
                )

                file_url = (
                    file_info
                    .get("links", {})
                    .get("self")
                )

                if (
                    key.lower().endswith(".pdf")
                    and file_url
                ):
                    return file_url

        except requests.RequestException as e:
            print(
                "Repository PDF resolution failed:",
                str(e)
            )

        return None

    # ---------------------------------
    # Download PDF
    # ---------------------------------

    def download(
        self,
        paper: dict
    ):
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

            return None

        filename = (
            self.make_filename(
                paper
            )
        )

        output_path = (
            self.output_dir
            / filename
        )

        # Already downloaded
        if output_path.exists():
            print(
                "\nPDF already downloaded:"
            )

            print(
                output_path
            )

            return str(
                output_path
            )

        print(
            "\nDownloading:"
        )

        print(
            paper.get(
                "title"
            )
        )

        print(
            "URL:",
            pdf_url
        )

        try:
            response = requests.get(
                pdf_url,
                timeout=60,
                stream=True,
                headers={
                    "User-Agent":
                    "ResearchMind/1.0"
                }
            )

            response.raise_for_status()

            content_type = (
                response.headers
                .get(
                    "Content-Type",
                    ""
                )
                .lower()
            )

            # Don't blindly save HTML
            if (
                "pdf" not in content_type
                and not pdf_url.lower().endswith(
                    ".pdf"
                )and "/files/" not in pdf_url.lower()
            ):
                print(
                    "URL did not return a PDF."
                )

                print(
                    "Content-Type:",
                    content_type
                )

                return None

            with open(
                output_path,
                "wb"
            ) as f:
                for chunk in response.iter_content(
                    chunk_size=1024 * 1024
                ):
                    if chunk:
                        f.write(
                            chunk
                        )

            print(
                "Downloaded:"
            )

            print(
                output_path
            )

            return str(
                output_path
            )

        except requests.RequestException as e:
            print(
                "\nDownload failed:"
            )

            print(
                str(e)
            )

            return None