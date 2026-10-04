import re


def clean_text(text: str) -> str:
    """
    Clean extracted PDF text while preserving readable content.
    """

    if not text:
        return ""

    # Normalize line endings
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Remove excessive spaces
    text = re.sub(r"[ \t]+", " ", text)

    # Reduce excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Remove spaces at beginning/end of lines
    text = "\n".join(
        line.strip()
        for line in text.split("\n")
    )

    return text.strip()