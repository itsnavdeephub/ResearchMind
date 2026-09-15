class ReaderAgent:
    """Summarize the retrieved evidence into a concise research answer."""

    def read(self, query: str, evidence: list[dict]) -> str:
        if not evidence:
            return f"No evidence was retrieved for the question: {query}."

        snippets = []
        for item in evidence[:3]:
            payload = item.get("payload", {})
            text = payload.get("text", "").strip().replace("\n", " ")
            if text:
                snippets.append(text[:220])

        return (
            f"Using the retrieved evidence, the most relevant passages suggest: "
            + " | ".join(snippets)
        )
