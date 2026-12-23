from backend.ingestion.pipeline import process_document


PDF_PATH = "data/test_papers/sample.pdf"


if __name__ == "__main__":

    document = process_document(PDF_PATH)

    print("\n========== DOCUMENT ==========")

    print("Document ID:", document["document_id"])

    print("Title:", document["title"])

    print("DOI:", document["doi"])

    print("Year:", document["publication_year"])

    print("Sections:", len(document["sections"]))

    print("Chunks:", len(document["chunks"]))

    print("Images:", len(document["images"]))