"""Streamlit demo UI: watch the CertReady agents collaborate in real time.

Run with: streamlit run app.py
"""

import asyncio

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="CertReady", page_icon="🎓", layout="wide")
st.title("🎓 CertReady — Certification Readiness Copilot")
st.caption(
    "Multi-agent reasoning demo on Microsoft Agent Framework. "
    "All data is synthetic and for demonstration only. You are interacting with AI agents."
)

with st.sidebar:
    st.header("How it works")
    st.markdown(
        """
1. **Orchestrator** decomposes and validates the goal
2. **Curator** retrieves cited learning content *(Foundry IQ)*
3. **Scheduler** computes capacity *(Work IQ + Fabric IQ signals)*
4. **Planner** builds capacity-aware study plans
5. **Engagement** times reminders to work rhythms
6. **Assessor** generates cited questions, diagnoses readiness, and triggers replanning
7. **Insights** summarises team risk for the manager
        """
    )
    st.markdown("**Try:** `Get TEAM-A ready for AZ-204 by 2026-08-15`")


@st.cache_resource(show_spinner="Connecting to the model deployment...")
def get_agents():
    from agents.factory import create_agents

    return create_agents()


def render_event(step: str, agent: str, content: str, data) -> None:
    with st.chat_message("assistant"):
        st.markdown(f"#### {step}")
        st.caption(f"Agent: {agent}")
        st.markdown(content)
        if data is not None:
            with st.expander("Structured output (workflow state)"):
                st.json(data)


if "history" not in st.session_state:
    st.session_state.history = []

# Replay earlier turns so results survive Streamlit reruns.
for turn in st.session_state.history:
    with st.chat_message("user"):
        st.markdown(turn["request"])
    for event in turn["events"]:
        render_event(*event)

request = st.chat_input("Ask as a manager, e.g. 'Get TEAM-A ready for AZ-204 by 2026-08-15'")

if request:
    with st.chat_message("user"):
        st.markdown(request)

    events: list[tuple] = []

    async def stream_flow():
        from agents.orchestrator import CertReadyOrchestrator

        orchestrator = CertReadyOrchestrator(agents=get_agents())
        async for event in orchestrator.run(request):
            record = (event.step, event.agent, event.content, event.data)
            events.append(record)
            render_event(*record)

    try:
        with st.spinner("Agents collaborating..."):
            asyncio.run(stream_flow())
        st.success("Workflow complete.")
    except Exception as exc:
        st.error(
            "The workflow stopped unexpectedly. Partial results above are "
            "preserved. Check your model deployment, credentials, and Azure "
            f"quota, then try again.\n\nDetails: {exc}"
        )
    st.session_state.history.append({"request": request, "events": events})
