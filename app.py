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
1. **Orchestrator** decomposes the goal
2. **Curator** retrieves cited learning content *(Foundry IQ)*
3. **Scheduler** computes capacity *(Work IQ + Fabric IQ signals)*
4. **Planner** builds capacity-aware study plans
5. **Engagement** times reminders to work rhythms
6. **Assessor** generates cited questions, diagnoses readiness, and triggers replanning
7. **Insights** summarises team risk for the manager
        """
    )
    st.markdown("**Try:** `Get TEAM-A ready for AZ-204 by 2026-08-15`")

request = st.chat_input("Ask as a manager, e.g. 'Get TEAM-A ready for AZ-204 by 2026-08-15'")

if request:
    with st.chat_message("user"):
        st.markdown(request)

    async def stream_flow():
        from agents.orchestrator import CertReadyOrchestrator

        orchestrator = CertReadyOrchestrator()
        async for event in orchestrator.run(request):
            with st.chat_message("assistant"):
                st.markdown(f"#### {event.step}")
                st.caption(f"Agent: {event.agent}")
                st.markdown(event.content)
                if event.data is not None:
                    with st.expander("Structured output (workflow state)"):
                        st.json(event.data)

    with st.spinner("Agents collaborating..."):
        asyncio.run(stream_flow())
    st.success("Workflow complete.")
