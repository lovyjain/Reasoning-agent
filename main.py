"""CLI entry point: run the full CertReady multi-agent flow in the terminal.

Usage:
    python main.py
    python main.py "Get TEAM-A ready for AZ-204 by 2026-08-15"
"""

import asyncio
import os
import sys

from dotenv import load_dotenv

DEFAULT_REQUEST = "Get TEAM-A (5 cloud engineers) ready for AZ-204 by 2026-08-15."


def _maybe_enable_otel():
    if os.getenv("ENABLE_OTEL", "").lower() != "true":
        return
    try:
        from agent_framework.observability import configure_otel_providers

        configure_otel_providers()
        print("[otel] observability enabled\n")
    except Exception as exc:  # tracing must never break the demo
        print(f"[otel] could not enable observability: {exc}\n")


async def run(request: str) -> None:
    from agents.orchestrator import CertReadyOrchestrator

    orchestrator = CertReadyOrchestrator()
    async for event in orchestrator.run(request):
        print(f"\n{'=' * 70}\n{event.step}  —  agent: {event.agent}\n{'=' * 70}")
        print(event.content)


if __name__ == "__main__":
    load_dotenv()
    _maybe_enable_otel()
    request = " ".join(sys.argv[1:]) or DEFAULT_REQUEST
    print(f"Manager request: {request}")
    try:
        asyncio.run(run(request))
    except KeyboardInterrupt:
        print("\n[aborted] interrupted by user")
        sys.exit(130)
    except Exception as exc:
        print(f"\n[error] workflow failed: {exc}")
        print("Check the model configuration in .env and your Azure quota, then retry.")
        sys.exit(1)
