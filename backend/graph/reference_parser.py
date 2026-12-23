import re


class ReferenceParser:

    DOI_PATTERN = re.compile(
        r"doi:\s*(10\.\d{4,9}/[-._;()/:A-Z0-9]+)",
        re.IGNORECASE
    )

    REFERENCE_PATTERN = re.compile(
        r"\[(\d+)\]\s*(.*?)(?=\s*\[\d+\]|\Z)",
        re.DOTALL
    )

    @classmethod
    def clean_text(cls, text: str) -> str:

        text = text.replace(
            "\n",
            " "
        )

        # Remove HTML tags
        text = re.sub(
            r"<[^>]+>",
            "",
            text
        )

        # Remove excessive whitespace
        text = re.sub(
            r"\s+",
            " ",
            text
        )

        return text.strip()

    @classmethod
    def extract_doi(
        cls,
        text: str
    ):

        match = cls.DOI_PATTERN.search(
            text
        )

        if not match:
            return None

        doi = match.group(1)

        # Remove trailing punctuation
        doi = doi.rstrip(
            ".,;)"
        )

        return doi

    @classmethod
    def extract_title(
        cls,
        reference: str
    ):

        reference = cls.clean_text(
            reference
        )

        # Remove DOI
        reference = re.sub(
            r"doi:\s*10\.\d{4,9}/\S+",
            "",
            reference,
            flags=re.IGNORECASE
        )

        reference = reference.strip(
            " .;"
        )

        # Most journal references have:
        #
        # Authors. Title. Journal.
        #
        # Therefore title is usually
        # between first and second period.

        parts = [
            part.strip()
            for part in
            reference.split(".")
            if part.strip()
        ]

        if len(parts) >= 2:

            return parts[1]

        return reference

    @classmethod
    def parse(
        cls,
        text: str
    ):

        references = []

        matches = cls.REFERENCE_PATTERN.finditer(
            text
        )

        for match in matches:

            number = int(
                match.group(1)
            )

            raw_reference = (
                match.group(2)
            )

            clean_reference = (
                cls.clean_text(
                    raw_reference
                )
            )

            doi = cls.extract_doi(
                clean_reference
            )

            title = cls.extract_title(
                clean_reference
            )

            references.append({

                "reference_number":
                    number,

                "title":
                    title,

                "doi":
                    doi,

                "raw_text":
                    clean_reference
            })

        return references