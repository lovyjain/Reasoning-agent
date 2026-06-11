# 🎓 CertReady — Capacity-Aware Certification Readiness Copilot

**Agents League · Battle #2 — Reasoning Agents with Microsoft Foundry**

A manager says *“Get TEAM-A ready for AZ-204 by August 15”* — and a team of six
specialised AI agents reasons over grounded knowledge, a role/certification
ontology, and per-employee work signals to deliver cited learning paths,
capacity-aware study plans, grounded practice assessments, an automatic
replanning loop for at-risk learners, and a privacy-conscious manager
readiness report.

> ⚠️ **All data in this repository is synthetic and for demonstration only.**
> No real employees, customers, or organisational documents are represented.
> Identifiers like `EMP-001` / `L-1001` / `TEAM-A` are fabricated.
> You are interacting with AI agents; outputs should be reviewed by a human
> before any real-world decision.

---

## Architecture

```
Manager request
      │
      ▼
┌─────────────────────── Orchestrator (Planner–Executor) ───────────────────────┐
│ owns workflow state, routes steps, runs the citation critic & replan loop     │
└───┬───────────┬──────────────┬──────────────┬───────────────┬─────────────────┘
    ▼           ▼              ▼              ▼               ▼
 Learning    Study Plan     Engagement    Assessment      Manager
 Path        Generator      Agent         Agent           Insights Agent
 Curator        │              │             │                │
    │           │              │             │                │
 Foundry IQ  Fabric IQ +    Work IQ       Foundry IQ +     Work IQ +
 knowledge   Work IQ        signals       Fabric IQ        Fabric IQ
 base        (capacity      (reminder     (cited Qs +      (aggregate
 (cited      maths +        timing)       readiness        readiness &
 content)    ontology)                    rules)           risk)
```

| Agent | Responsibility | Tools / grounding | Reasoning pattern |
|---|---|---|---|
| **Orchestrator** (`agents/orchestrator.py`) | Decompose goal, route steps, own workflow state, enforce citation gate, drive replan loop | intake agent + deterministic schedulers | Planner–Executor, Critic/Verifier |
| **Learning Path Curator** | Map certification → skills → approved, **cited** content | Foundry IQ knowledge base, ontology, optional Microsoft Learn MCP | Grounded retrieval with citation enforcement |
| **Study Plan Generator** | Per-person weekly schedules that never exceed computed capacity | Capacity report tool (deterministic), readiness rules | Constraint-based planning |
| **Engagement Agent** | Reminder timing aligned to each person's work rhythm | Work-signal tools (Work IQ simulation) | Context-aware personalisation |
| **Assessment Agent** | Cited practice questions; per-learner readiness diagnosis | Knowledge base, readiness rules, ontology | Critic/Verifier + self-correction loop |
| **Manager Insights Agent** | Team-level readiness, risk flags, recommended actions — aggregates only | Team work signals, readiness rules | Privacy-conscious aggregation |

### Microsoft IQ layer integration

- **Foundry IQ (grounded knowledge)** — `tools/knowledge_base.py`. By default a
  local retriever over `data/docs/` that enforces Foundry IQ behaviour (every
  passage carries a `[source: file#section]` citation; unknown topics return a
  refusal, never an invention). Setting `AZURE_SEARCH_ENDPOINT` switches the
  same tool to an Azure AI Search index — the storage layer behind a Foundry IQ
  knowledge base — without changing any agent code.
- **Fabric IQ (semantic layer, simulated)** — `data/ontology.json` +
  `tools/ontology.py`. An ontology connecting *role → certification → skills →
  recommended hours → pass thresholds → prerequisites → readiness rules* that
  the planner and assessor reason over.
- **Work IQ (work context, simulated)** — `data/work_signals.json` +
  `tools/work_signals.py`. Meeting load, focus hours, preferred learning slots,
  and recurring blocked windows drive capacity maths and reminder timing.

### End-to-end flow

1. **Intake** extracts `{team, certification, deadline}` from the manager's
   request. The parsed goal is treated as untrusted input: it is validated
   against the known teams/certifications and the deadline is normalised to
   ISO format (`tools/validation.py`). Off-topic or unanswerable requests end
   with a guidance message instead of an error.
2. **Curator** builds a learning path; an orchestrator-side **citation critic**
   rejects any uncited output and forces a grounded retry. If the retry is
   also ungrounded, the pipeline proceeds but the content is explicitly
   marked unverified (proceed-with-warning policy) — the same gate applies to
   the Assessment Agent's questions.
3. **Scheduler tool** (deterministic, unit-tested) computes per-person weekly
   study capacity from work signals and flags infeasible deadlines.
4. **Planner** turns capacity numbers + cited content into weekly milestones.
5. **Engagement Agent** times nudges to focus windows and preferred slots.
6. **Assessment Agent** generates 5 cited practice questions, then diagnoses
   per-learner readiness from (simulated, deterministic) practice results.
   Learners flagged `replan_needed` are sent **back to the planner** with the
   diagnosis — the visible multi-step self-correction loop.
7. **Manager Insights Agent** reports team readiness and risk using employee
   IDs and aggregates only.

---

## Setup

Prereqs: Python 3.10+, an Azure subscription with a Microsoft Foundry project
(or an Azure OpenAI resource) and a `gpt-4o` (or `gpt-4o-mini`) deployment.

```bash
git clone https://github.com/lovyjain/Reasoning-agent.git
cd Reasoning-agent
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # then fill in your endpoint + deployment name
```

In `.env`, set **one** of:

- `AZURE_AI_PROJECT_ENDPOINT` — Foundry project endpoint (recommended; uses
  `DefaultAzureCredential`, so run `az login` first), or
- `AZURE_OPENAI_ENDPOINT` (+ `AZURE_OPENAI_API_KEY` or `az login`).

Optional: `ENABLE_LEARN_MCP=true` attaches the **Microsoft Learn MCP server**
to the Curator; `ENABLE_OTEL=true` turns on OpenTelemetry tracing.

## Run the demo

```bash
# Terminal demo (full agent pipeline, streamed step by step)
python main.py "Get TEAM-A ready for AZ-204 by 2026-08-15"

# Web demo (recommended for judging)
streamlit run app.py
```

Things to try:

- `Get TEAM-A ready for AZ-204 by 2026-08-15` — the main scenario; EMP-003
  (26 meeting hrs/week, 6 focus hrs) gets flagged capacity-constrained and the
  assessment loop triggers a revised plan.
- `Help TEAM-B prepare for AZ-400` — no deadline given; intake chooses one.

## Test

The eval suite runs **fully offline** (no Azure account needed) and guards the
grounding, planning, and reproducibility guarantees:

```bash
pytest evals/ -v
```

What is covered:

- **Grounding** — retrieval always returns citations; unknown topics produce a
  refusal; the citation critic rejects uncited agent output.
- **Planning constraints** — weekly capacity never exceeds the 2 h/day org
  rule, heavy meeting load reduces capacity, infeasible deadlines report an
  explicit shortfall instead of a fantasy plan.
- **Semantic layer & reproducibility** — ontology lookups are exact, simulated
  assessment results are deterministic, JSON extraction survives LLM noise.
- **Orchestration flow** — the full pipeline is exercised end-to-end with
  scripted stub agents: all seven steps fire in order, the citation critic
  forces a grounded retry, the replan loop targets only flagged learners, and
  no replan happens when everyone is ready.
- **Input validation & resilience** — off-topic requests and hallucinated
  teams/certifications stop with guidance instead of crashing; human-format
  deadlines are normalised; transient rate-limit errors are retried with
  backoff while configuration errors surface immediately; workflow state is
  reset between runs; persistently ungrounded output is marked unverified.

For end-to-end (Azure-connected) verification, run `python main.py` and check
that every curator/assessor output contains `[source: ...]` markers and that
step 6c (replan) fires for at-risk learners.

## Deploy

### Option A — Docker (any container host)

```bash
docker build -t certready .
docker run -p 8501:8501 \
  -e AZURE_OPENAI_ENDPOINT=... -e AZURE_OPENAI_API_KEY=... \
  -e AZURE_AI_MODEL_DEPLOYMENT=gpt-4o \
  certready
# open http://localhost:8501
```

### Option B — Hosted Agents in Foundry Agent Service (production story)

1. Push the image to Azure Container Registry:
   ```bash
   az acr build --registry <your-acr> --image certready:v1 .
   ```
2. In the Foundry portal, create a **Hosted Agent** from the image. Foundry
   provisions compute, assigns a **Microsoft Entra agent identity**, and
   exposes a dedicated endpoint.
3. Grant that agent identity access to the model deployment and (if used) the
   Azure AI Search index — no keys in the image, no `.env` in production.
4. Use immutable version tags (`v1`, `v2`) for staged rollouts.

### Optional — real Foundry IQ knowledge base

1. Create an Azure AI Search resource and a Foundry IQ knowledge base over the
   files in `data/docs/` (upload to Blob Storage and add as a knowledge source).
2. Set `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_INDEX`, `AZURE_SEARCH_API_KEY`
   in `.env` — `tools/knowledge_base.py` switches automatically.

## Responsible AI

- **Grounding with refusal** — agents must cite approved sources; the
  knowledge tool returns *"Do not invent an answer"* for unknown topics and a
  critic gate rejects uncited output. Output that stays ungrounded after a
  corrective retry is surfaced with an explicit "not verified" warning rather
  than presented as fact.
- **Input guardrails** — intake output is validated before any agent or
  scheduler consumes it; unknown teams, unknown certifications, and
  unparseable requests produce guidance, and malformed deadlines are
  normalised instead of trusted.
- **Privacy by design** — synthetic IDs only; the Manager Insights Agent is
  instructed to report aggregates, never rank individuals or speculate about
  personal circumstances.
- **Human oversight** — outputs are recommendations; exam booking and manager
  actions stay with humans, and the UI discloses that users are talking to AI.
- **Deterministic guardrails** — capacity maths and readiness thresholds live
  in unit-tested Python, not in the prompt, so the planner cannot be talked
  into violating organisational rules.

## Project layout

```
agents/          orchestrator (planner-executor + critic + replan loop), agent factory
tools/           knowledge base (Foundry IQ), ontology (Fabric IQ), work signals (Work IQ),
                 deterministic scheduling, assessment simulation, JSON utilities
data/            synthetic learners, work signals, ontology
data/docs/       synthetic knowledge-base documents (cited sources)
evals/           offline test suite (grounding, planning constraints, determinism)
app.py           Streamlit demo UI
main.py          CLI demo
Dockerfile       container image for Docker / Hosted Agents deployment
```

## Tech stack

Python 3.11 · [Microsoft Agent Framework](https://github.com/microsoft/agent-framework)
· Azure AI Foundry model deployment (gpt-4o) · `azure-identity` · Streamlit ·
pytest · optional: Microsoft Learn MCP server, Azure AI Search (Foundry IQ),
OpenTelemetry.
