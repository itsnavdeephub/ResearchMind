import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


class MinerUParser:

    def __init__(self, output_dir: str = "data/processed"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    def _resolve_cli(self) -> str:
        executable_dir = Path(sys.executable).parent
        prefix_dir = Path(sys.prefix) / ("Scripts" if sys.platform == "win32" else "bin")

        candidates = [
            executable_dir / "mineru",
            executable_dir / "mineru.exe",
            prefix_dir / "mineru",
            prefix_dir / "mineru.exe",
            Path.home() / "researchmind-env" / "bin" / "mineru",
            Path.home() / "researchmind-env" / "Scripts" / "mineru.exe",
        ]

        for candidate in candidates:
            if candidate.exists():
                return str(candidate)

        resolved = shutil.which("mineru")
        if resolved:
            return resolved

        raise FileNotFoundError(
            "MinerU CLI not found in the active Python environment. "
            "Activate the project venv and install dependencies before running the pipeline."
        )

    @staticmethod
    def _environment() -> dict:
        env = os.environ.copy()
        venv_bin = str(Path(sys.prefix) / ("Scripts" if sys.platform == "win32" else "bin"))
        exec_bin = str(Path(sys.executable).parent)
        current_path = env.get("PATH", "")
        env["PATH"] = f"{exec_bin}:{venv_bin}:{current_path}"
        for key in [
            "OPENBLAS_NUM_THREADS",
            "OMP_NUM_THREADS",
            "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS",
        ]:
            env[key] = "1"
        return env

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

        with open(pdf_path, "rb") as f:
            header = f.read(1024)
        if b"%PDF-" not in header:
            raise ValueError(
                f"File '{pdf_path.name}' is not a valid PDF document (received {header[:40]!r}). "
                "The remote server may have returned an HTML error or anti-bot challenge page."
            )

        paper_output = self.output_dir / pdf_path.stem

        paper_output.mkdir(
            parents=True,
            exist_ok=True
        )

        command = [
            self._resolve_cli(),
            "parse",
            str(pdf_path),
            "--tier",
            "flash",
            "--format",
            "markdown",
            "--output",
            str(paper_output / f"{pdf_path.stem}.md"),
        ]

        start_time = time.perf_counter()

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=True,
                env=self._environment(),
            )

        except subprocess.CalledProcessError as e:
            elapsed_time = time.perf_counter() - start_time

            print(f"MinerU failed after {elapsed_time:.2f} seconds")

            raise RuntimeError(
                "MinerU parsing failed.\n"
                f"STDOUT:\n{e.stdout}\n"
                f"STDERR:\n{e.stderr}"
            ) from e

        elapsed_time = time.perf_counter() - start_time

        print(
            f"MinerU processing completed in {elapsed_time:.2f} seconds"
        )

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
            "stdout": result.stdout,
            "stderr": result.stderr
        }
