"""Grounding evals: the knowledge-base tool must always return cited,
relevant passages, and the citation critic must reject ungrounded output."""

from agents.orchestrator import verify_citations
from tools.knowledge_base import retrieve, search_knowledge_base


def test_every_result_is_cited():
    result = search_knowledge_base("Azure Functions triggers and bindings")
    assert "[source:" in result
    passages = result.split("\n\n")
    assert all("[source:" in p for p in passages)


def test_retrieval_is_relevant():
    chunks = retrieve("Azure Functions triggers")
    assert chunks, "expected at least one passage"
    assert chunks[0].source == "az204_study_notes.md"
    assert chunks[0].section == "Azure Functions"


def test_unknown_topic_refuses_instead_of_inventing():
    result = search_knowledge_base("qzx unmatchable nonsense token")
    assert "Do not invent" in result


def test_citation_critic_accepts_grounded_output():
    ok, _ = verify_citations("Functions support triggers [source: az204_study_notes.md#Azure Functions]")
    assert ok


def test_citation_critic_rejects_ungrounded_output():
    ok, verdict = verify_citations("Azure Functions are serverless, trust me.")
    assert not ok
    assert "Rejected" in verdict
