from backend.ingestion.pipeline import process_document


PDF_PATH = (
    "data/external/pdfs/"
    "8c5dc4ca43ea1585.pdf"
)


if __name__ == "__main__":

    print("\n================================")
    print("     AUTOMATIC MINERU TEST")
    print("================================")

    print("\nPDF:")
    print(PDF_PATH)

    try:

        document = process_document(
            PDF_PATH
        )

        print("\n================================")
        print("       MINERU SUCCESS")
        print("================================")

        print(
            "\nDocument ID:",
            document.get("document_id")
        )

        print(
            "Title:",
            document.get("title")
        )

        print(
            "DOI:",
            document.get("doi")
        )

        print(
            "Year:",
            document.get("year")
        )

        print(
            "Sections:",
            len(
                document.get(
                    "sections",
                    []
                )
            )
        )

        print(
            "Chunks:",
            len(
                document.get(
                    "chunks",
                    []
                )
            )
        )

    except Exception as e:

        print("\n================================")
        print("       MINERU FAILED")
        print("================================")

        print(
            type(e).__name__,
            ":",
            str(e)
        )

        raise