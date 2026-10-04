from backend.ingestion.mineru_parser import MinerUParser


parser = MinerUParser(
    output_dir="data/processed"
)


def process_pdf(pdf_path: str) -> dict:

    result = parser.parse(pdf_path)

    return result