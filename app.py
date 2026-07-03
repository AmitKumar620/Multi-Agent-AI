import streamlit as st
import sys
import io
from contextlib import redirect_stdout

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Research Agent",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Syne:wght@700;800&display=swap');

  /* Reset Streamlit chrome */
  #MainMenu, footer, header { visibility: hidden; }
  .block-container { padding: 2.5rem 3rem 4rem; max-width: 1100px; }

  /* Typography */
  html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

  /* Hero */
  .hero-title {
    font-family: 'Syne', sans-serif;
    font-size: clamp(2.2rem, 5vw, 3.4rem);
    font-weight: 800;
    line-height: 1.1;
    letter-spacing: -0.03em;
    color: #0f172a;
    margin: 0 0 .4rem;
  }
  .hero-sub {
    font-size: 1rem;
    color: #64748b;
    margin-bottom: 2.2rem;
    font-weight: 400;
  }
  .accent { color: #6366f1; }

  /* Pipeline step cards */
  .step-card {
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 1.1rem 1.4rem;
    margin-bottom: .8rem;
    background: #fff;
    display: flex;
    align-items: flex-start;
    gap: 1rem;
    transition: border-color .2s;
  }
  .step-card.active  { border-color: #6366f1; background: #f5f3ff; }
  .step-card.done    { border-color: #22c55e; background: #f0fdf4; }
  .step-card.pending { opacity: .45; }

  .step-badge {
    width: 28px; height: 28px; min-width: 28px;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: .75rem; font-weight: 600;
    background: #e2e8f0; color: #64748b;
  }
  .step-card.active  .step-badge { background: #6366f1; color: #fff; }
  .step-card.done    .step-badge { background: #22c55e; color: #fff; }

  .step-label { font-size: .92rem; font-weight: 600; color: #0f172a; }
  .step-desc  { font-size: .8rem; color: #64748b; margin-top: .1rem; }

  /* Result panels */
  .result-panel {
    border-radius: 12px;
    padding: 1.3rem 1.5rem;
    margin-bottom: 1rem;
    border: 1px solid #e2e8f0;
  }
  .result-panel h4 {
    font-family: 'Syne', sans-serif;
    font-size: 1rem;
    font-weight: 700;
    margin: 0 0 .7rem;
    color: #0f172a;
  }
  .result-panel.search  { border-left: 4px solid #6366f1; }
  .result-panel.reader  { border-left: 4px solid #0ea5e9; }
  .result-panel.report  { border-left: 4px solid #f59e0b; }
  .result-panel.critic  { border-left: 4px solid #10b981; }

  /* Run button */
  div[data-testid="stButton"] > button {
    background: #6366f1;
    color: #fff;
    border: none;
    border-radius: 8px;
    padding: .65rem 1.8rem;
    font-weight: 600;
    font-size: .95rem;
    cursor: pointer;
    width: 100%;
    transition: background .15s;
  }
  div[data-testid="stButton"] > button:hover { background: #4f46e5; }

  /* Input */
  div[data-testid="stTextInput"] input {
    border-radius: 8px;
    border: 1.5px solid #e2e8f0;
    padding: .65rem 1rem;
    font-size: .95rem;
    transition: border-color .2s;
  }
  div[data-testid="stTextInput"] input:focus { border-color: #6366f1; }

  /* Divider */
  hr { border: none; border-top: 1px solid #f1f5f9; margin: 2rem 0; }

  /* Scrollable log box */
  .log-box {
    background: #0f172a;
    color: #94a3b8;
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-size: .75rem;
    border-radius: 10px;
    padding: 1rem 1.2rem;
    max-height: 220px;
    overflow-y: auto;
    white-space: pre-wrap;
    line-height: 1.6;
  }
</style>
""", unsafe_allow_html=True)

# ── Helpers ───────────────────────────────────────────────────────────────────
STEPS = [
    ("Search Agent",  "Finds recent, reliable information across the web"),
    ("Reader Agent",  "Scrapes the top URL for deeper content"),
    ("Writer",        "Drafts a structured research report"),
    ("Critic",        "Reviews and scores the report"),
]

def render_pipeline_status(active: int):
    """Render the 4-step pipeline tracker. active = 0-based index, -1 = idle."""
    html = ""
    for i, (label, desc) in enumerate(STEPS):
        if active == -1:
            state = "pending"
        elif i < active:
            state = "done"
        elif i == active:
            state = "active"
        else:
            state = "pending"

        icon = "✓" if state == "done" else ("▶" if state == "active" else str(i + 1))
        html += f"""
        <div class="step-card {state}">
          <div class="step-badge">{icon}</div>
          <div>
            <div class="step-label">{label}</div>
            <div class="step-desc">{desc}</div>
          </div>
        </div>"""
    st.markdown(html, unsafe_allow_html=True)


def result_panel(kind: str, title: str, content: str):
    content_escaped = content.replace("<", "&lt;").replace(">", "&gt;")
    st.markdown(f"""
    <div class="result-panel {kind}">
      <h4>{title}</h4>
      <p style="font-size:.87rem;color:#334155;white-space:pre-wrap;margin:0">{content_escaped}</p>
    </div>""", unsafe_allow_html=True)

# ── Session state defaults ────────────────────────────────────────────────────
for key in ["running", "done", "state", "log", "current_step"]:
    if key not in st.session_state:
        st.session_state[key] = False if key in ("running", "done") else (
            {} if key == "state" else ("" if key == "log" else -1)
        )

# ── Layout ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero-title">Research <span class="accent">Agent</span></div>
<div class="hero-sub">Multi-agent pipeline · Search → Read → Write → Review</div>
""", unsafe_allow_html=True)

left, right = st.columns([1, 1.6], gap="large")

with left:
    st.markdown("#### Topic")
    topic = st.text_input(
        label="topic",
        label_visibility="collapsed",
        placeholder="e.g. Quantum computing breakthroughs 2025",
        disabled=st.session_state.running,
    )

    run_clicked = st.button(
        "Run Research Pipeline",
        disabled=st.session_state.running or not topic.strip(),
    )

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown("**Pipeline steps**")
    pipeline_placeholder = st.empty()
    with pipeline_placeholder.container():
        render_pipeline_status(st.session_state.current_step)

    if st.session_state.log:
        st.markdown("<br>**Console log**", unsafe_allow_html=True)
        log_escaped = st.session_state.log.replace("<", "&lt;").replace(">", "&gt;")
        st.markdown(f'<div class="log-box">{log_escaped}</div>', unsafe_allow_html=True)

with right:
    results_placeholder = st.empty()

    def render_results(state: dict):
        with results_placeholder.container():
            if not state:
                st.markdown(
                    '<p style="color:#94a3b8;font-size:.9rem;margin-top:2rem">'
                    'Results will appear here after the pipeline runs.</p>',
                    unsafe_allow_html=True,
                )
                return
            if "search_results" in state:
                result_panel("search", "🔍 Search Results", state["search_results"])
            if "scraped_content" in state:
                result_panel("reader", "📄 Scraped Content", state["scraped_content"])
            if "report" in state:
                result_panel("report", "📝 Research Report", state["report"])
            if "feedback" in state:
                result_panel("critic", "🧠 Critic Feedback", state["feedback"])

    render_results(st.session_state.state)

# ── Pipeline execution ────────────────────────────────────────────────────────
if run_clicked and topic.strip():
    st.session_state.running = True
    st.session_state.done = False
    st.session_state.state = {}
    st.session_state.log = ""
    st.session_state.current_step = -1

    log_lines = []

    def append_log(text: str):
        log_lines.append(text)
        st.session_state.log = "\n".join(log_lines)

    try:
        from agents import build_reader_agent, build_search_agent, writer_chain, critic_chain

        # ── Step 1: Search ────────────────────────────────────────────────────
        st.session_state.current_step = 0
        pipeline_placeholder.empty()
        with pipeline_placeholder.container():
            render_pipeline_status(0)

        append_log("[1/4] Search agent running…")
        search_agent = build_search_agent()

        buf = io.StringIO()
        with redirect_stdout(buf):
            search_results = search_agent.invoke({
                "messages": [("user", f"Find recent, reliable and detailed information about : {topic}")]
            })
        append_log(buf.getvalue().strip())

        st.session_state.state["search_results"] = search_results["messages"][-1].content
        render_results(st.session_state.state)

        # ── Step 2: Reader ────────────────────────────────────────────────────
        st.session_state.current_step = 1
        pipeline_placeholder.empty()
        with pipeline_placeholder.container():
            render_pipeline_status(1)

        append_log("\n[2/4] Reader agent scraping top URL…")
        reader_agent = build_reader_agent()

        buf = io.StringIO()
        with redirect_stdout(buf):
            reader_results = reader_agent.invoke({
                "messages": [("user",
                    f"Based on the following search results about '{topic}', "
                    f"pick the most relevant URL and scrape it for deeper content.\n\n"
                    f"Search Results:\n{st.session_state.state['search_results'][:800]}")]
            })
        append_log(buf.getvalue().strip())

        st.session_state.state["scraped_content"] = reader_results["messages"][-1].content
        render_results(st.session_state.state)

        # ── Step 3: Writer ────────────────────────────────────────────────────
        st.session_state.current_step = 2
        pipeline_placeholder.empty()
        with pipeline_placeholder.container():
            render_pipeline_status(2)

        append_log("\n[3/4] Writer drafting report…")
        research_combined = (
            f"SEARCH RESULTS:\n{st.session_state.state['search_results']}\n\n"
            f"DETAILED SCRAPED CONTENT:\n{st.session_state.state['scraped_content']}"
        )

        buf = io.StringIO()
        with redirect_stdout(buf):
            st.session_state.state["report"] = writer_chain.invoke({
                "topic": topic,
                "research": research_combined,
            })
        append_log(buf.getvalue().strip())
        render_results(st.session_state.state)

        # ── Step 4: Critic ────────────────────────────────────────────────────
        st.session_state.current_step = 3
        pipeline_placeholder.empty()
        with pipeline_placeholder.container():
            render_pipeline_status(3)

        append_log("\n[4/4] Critic reviewing report…")
        buf = io.StringIO()
        with redirect_stdout(buf):
            st.session_state.state["feedback"] = critic_chain.invoke({
                "report": st.session_state.state["report"]
            })
        append_log(buf.getvalue().strip())
        render_results(st.session_state.state)

        # ── Done ──────────────────────────────────────────────────────────────
        st.session_state.current_step = 4   # all steps done → all green
        pipeline_placeholder.empty()
        with pipeline_placeholder.container():
            render_pipeline_status(4)

        append_log("\n✓ Pipeline complete.")
        st.session_state.done = True

    except ImportError as e:
        st.error(f"Could not import pipeline modules: {e}\nMake sure agents.py and tools.py are in the same directory.")
    except Exception as e:
        st.error(f"Pipeline error: {e}")
        append_log(f"\n✗ Error: {e}")
    finally:
        st.session_state.running = False
        st.rerun()

# ── Success banner ────────────────────────────────────────────────────────────
if st.session_state.done:
    st.success("✅ Research complete! All four pipeline stages finished successfully.")
    if st.button("Run another topic"):
        for key in ["done", "state", "log", "current_step"]:
            st.session_state[key] = {} if key == "state" else ("" if key == "log" else -1)
        st.session_state.done = False
        st.rerun()