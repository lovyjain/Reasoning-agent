"""Grounded retrieval over the approved synthetic knowledge base.

By default this is a local keyword retriever over data/docs/*.md that
simulates Foundry IQ behaviour: every result carries a citation in the
form [source: <file>#<section>]. If AZURE_SEARCH_ENDPOINT is configured,
queries are sent to an Azure AI Search index instead (the indexing setup
is described in the README), which is how the same code path connects to
a real Foundry IQ knowledge base.
"""

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

from pydantic import Field

from tools.data_store import DOCS_DIR


@dataclass
class Chunk:
    source: str
    section: str
    text: str

    @property
    def citation(self) -> str:
        return f"[source: {self.source}#{self.section}]"


_WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9/-]+")
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "are", "from", "into",
    "such", "should", "must", "can", "what", "which", "how", "about",
}


def _tokenize(text: str) -> set[str]:
    return {
        w.lower() for w in _WORD_RE.findall(text) if w.lower() not in _STOPWORDS
    }


@lru_cache(maxsize=1)
def _load_chunks() -> tuple[Chunk, ...]:
    chunks: list[Chunk] = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        section = "intro"
        buffer: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            heading = re.match(r"^#{1,3}\s+(.*)", line)
            if heading:
                if buffer and "".join(buffer).strip():
                    chunks.append(Chunk(path.name, section, "\n".join(buffer).strip()))
                section = heading.group(1).strip()
                buffer = []
            else:
                buffer.append(line)
        if buffer and "".join(buffer).strip():
            chunks.append(Chunk(path.name, section, "\n".join(buffer).strip()))
    return tuple(chunks)


def retrieve(query: str, top_k: int = 4) -> list[Chunk]:
    """Rank knowledge-base chunks by keyword overlap with the query."""
    query_tokens = _tokenize(query)
    scored = []
    for chunk in _load_chunks():
        section_tokens = _tokenize(chunk.section)
        body_tokens = _tokenize(chunk.text)
        score = 2 * len(query_tokens & section_tokens) + len(query_tokens & body_tokens)
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda pair: -pair[0])
    return [chunk for _, chunk in scored[:top_k]]


def _retrieve_azure_search(query: str, top_k: int) -> list[Chunk]:
    try:
        from azure.core.credentials import AzureKeyCredential
        from azure.search.documents import SearchClient
    except ImportError as exc:
        raise RuntimeError(
            "AZURE_SEARCH_ENDPOINT is set but the 'azure-search-documents' "
            "package is not installed. Run: pip install azure-search-documents"
        ) from exc

    client = SearchClient(
        endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
        index_name=os.environ.get("AZURE_SEARCH_INDEX", "certready-kb"),
        credential=AzureKeyCredential(os.environ["AZURE_SEARCH_API_KEY"]),
    )
    results = client.search(search_text=query, top=top_k)
    return [
        Chunk(doc.get("source", "azure-search"), doc.get("section", "result"), doc["content"])
        for doc in results
    ]


def search_knowledge_base(
    query: Annotated[str, Field(description="Topic or question to look up in the approved knowledge base")],
    top_k: Annotated[int, Field(description="Number of passages to return")] = 4,
) -> str:
    """Search the approved organisational knowledge base and return cited passages.

    Every passage ends with a citation marker like
    [source: az204_study_notes.md#Azure Functions]. Only content returned by
    this tool may be cited in answers, study plans, or assessment questions.
    """
    if os.getenv("AZURE_SEARCH_ENDPOINT"):
        chunks = _retrieve_azure_search(query, top_k)
    else:
        chunks = retrieve(query, top_k)
    if not chunks:
        return "No approved content found for this query. Do not invent an answer."
    return "\n\n".join(f"{c.text}\n{c.citation}" for c in chunks)
