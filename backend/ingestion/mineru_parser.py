from pathlib import Path
import subprocess


class MinerUParser:

    def __init__(self, output_dir: str = "data/processed"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    def parse(self, pdf_path: str) -> dict:

        pdf_path = Path(pdf_path)

        if not pdf_path.exists():
            raise FileNotFoundError(
                f"PDF not found: {pdf_path}"
            )

        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(
                "Only PDF files are supported."
            )

        paper_output = (
            self.output_dir / pdf_path.stem
        )

        paper_output.mkdir(
            parents=True,
            exist_ok=True
        )

        command = [
            "mineru",
            "-p",
            str(pdf_path),
            "-o",
            str(paper_output),
            "-b",
            "pipeline"
        ]

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=True
            )

        except subprocess.CalledProcessError as e:
            raise RuntimeError(
                "MinerU parsing failed.\n"
                f"STDOUT:\n{e.stdout}\n"
                f"STDERR:\n{e.stderr}"
            )

        # Find generated files
        markdown_files = list(
            paper_output.rglob("*.md")
        )

        json_files = list(
            paper_output.rglob("*.json")
        )

        image_files = []

        for extension in [
            "*.png",
            "*.jpg",
            "*.jpeg",
            "*.webp"
        ]:
            image_files.extend(
                paper_output.rglob(extension)
            )

        return {
            "filename": pdf_path.name,
            "output_directory": str(paper_output),
            "markdown_files": [
                str(p) for p in markdown_files
            ],
            "json_files": [
                str(p) for p in json_files
            ],
            "image_files": [
                str(p) for p in image_files
            ],
            "stdout": result.stdout
        }