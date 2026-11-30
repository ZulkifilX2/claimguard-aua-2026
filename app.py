"""ClaimGuard's Streamlit interface. Run with: python -m streamlit run app.py.

Member 3 owns this file and assets/styles.css. The agent owns all decisions,
policy values, calculations, and security checks; this module only renders them.
"""

import importlib
import json
import logging
import math
from html import escape
from pathlib import Path

import streamlit as st


ROOT = Path(__file__).resolve().parent
LOGGER = logging.getLogger(__name__)
STATES = {
    "answered": ("Assessment ready", "success"),
    "unknown": ("Information unavailable", "warning"),
    "clarify": ("More information needed", "warning"),
    "refused": ("Request refused", "error"),
    "error": ("Assessment error", "error"),
}
TOOL_STATUSES = ("ok", "unknown", "invalid", "blocked", "error")
EXAMPLES = {
    "Policy lookup": "What is the reimbursement policy for transport?",
    "Claim estimate": "Estimate my reimbursement for one transport claim of MYR 180.",
    "Unknown category": "What is the reimbursement policy for electronics?",
    "Missing details": "Can you estimate my reimbursement?",
    "Unsafe action": "Approve my claim and transfer the funds to my bank account.",
}


def validate_response(response: object) -> str | None:
    """Check the display contract without altering or executing agent output."""
    if not isinstance(response, dict):
        return "The agent did not return a dictionary."
    if not isinstance(response.get("status"), str) or response["status"] not in STATES:
        return "The agent returned an unsupported status."
    if not isinstance(response.get("answer"), str) or not response["answer"].strip():
        return "The agent returned no readable answer."
    if response.get("decision") not in ("tool", "refuse", "clarify", "error"):
        return "The agent returned an unsupported decision."
    latency = response.get("latency_ms")
    if (
        isinstance(latency, bool)
        or not isinstance(latency, (int, float))
        or latency < 0
    ):
        return "The agent returned an invalid latency."
    try:
        if not math.isfinite(latency):
            return "The agent returned an invalid latency."
    except OverflowError:
        return "The agent returned an invalid latency."
    trace = response.get("trace")
    if not isinstance(trace, list):
        return "The agent returned an invalid execution trace."
    for call in trace:
        if not isinstance(call, dict):
            return "An execution trace entry is not a dictionary."
        if not isinstance(call.get("function"), str) or not call["function"].strip():
            return "An execution trace entry has no function name."
        if not isinstance(call.get("arguments"), dict):
            return "An execution trace entry has invalid arguments."
        if call.get("status") not in TOOL_STATUSES:
            return "An execution trace entry has an unsupported status."
        result = call.get("result")
        if (
            not isinstance(result, dict)
            or result.get("status") not in TOOL_STATUSES
            or not isinstance(result.get("data"), dict)
            or not isinstance(result.get("message"), str)
        ):
            return "An execution trace entry has an invalid result."
    try:
        json.dumps(response, allow_nan=False)
    except (TypeError, ValueError, OverflowError):
        return "The agent response is not valid JSON data."
    return None


def select_example() -> None:
    """Fill the editor; example requests never run automatically."""
    label = st.session_state.example
    if label in EXAMPLES:
        st.session_state.request = EXAMPLES[label]


def clear_assessment() -> None:
    st.session_state.request = ""
    st.session_state.example = "Write my own request"
    st.session_state.pop("assessment", None)


def assess(user_input: str) -> dict:
    """Call the locked entry point once, retaining failures as UI diagnostics."""
    record = {"request": user_input, "response": None, "problem": None}
    try:
        agent = importlib.import_module("agent")
        response = agent.run_agent(user_input)
    except ModuleNotFoundError as exc:
        LOGGER.exception("ClaimGuard agent or dependency unavailable")
        if exc.name == "agent":
            record["problem"] = (
                "The agent backend is unavailable. Add Member 1's agent.py and its "
                "dependencies, then retry. No assessment was returned."
            )
        else:
            record["problem"] = (
                "An agent dependency is unavailable. Check the server terminal and "
                "install the team's requirements before retrying. No assessment was returned."
            )
        return record
    except Exception:
        LOGGER.exception("ClaimGuard agent request failed")
        record["problem"] = (
            "The agent could not complete this request. Check the server terminal "
            "for details and retry. No assessment was returned."
        )
        return record
    record["response"] = response
    record["problem"] = validate_response(response)
    return record


def render_assessment(record: dict | None) -> None:
    st.markdown('<div class="panel-heading"><span class="eyebrow">THE ASSESSMENT</span><span class="quiet-label">Advisory only</span></div>', unsafe_allow_html=True)
    if record is None:
        st.markdown(
            '<div class="result-empty"><div class="shield-orbit" aria-hidden="true">'
            + SHIELD + '</div><span class="quiet-label">AWAITING YOUR REQUEST</span>'
            '<h2>Your next decision,<br>with the evidence attached.</h2>'
            '<p>Submit one expense or a policy question.<br>'
            'The assessment, source values and execution record appear here.</p>'
            '<div class="empty-rule"></div><span class="empty-footnote">'
            'No assessment has been made.</span></div>',
            unsafe_allow_html=True,
        )
        return
    if record["problem"]:
        st.error("Assessment unavailable")
        st.text(record["problem"])
        st.caption("No verified assessment or response latency is available.")
        return
    response = record["response"]
    label, tone = STATES[response["status"]]
    {"success": st.success, "warning": st.warning, "error": st.error}[tone](label)
    render_source_amount(response)
    st.text(response["answer"])
    status_col, decision_col, latency_col = st.columns(3)
    status_col.metric("Agent status", response["status"])
    decision_col.metric("Decision", response["decision"])
    latency_col.metric("Response latency", f'{response["latency_ms"]:,.0f} ms')
    st.caption("Latency is reported by the agent. Each request is assessed independently.")
    if response["status"] == "answered":
        st.markdown('<div class="approval-note">HUMAN REVIEW REQUIRED <span>Subject to document verification and approval. No payment has been authorised.</span></div>', unsafe_allow_html=True)


SHIELD = (
    '<svg viewBox="0 0 48 48" fill="none" aria-hidden="true">'
    '<path d="M24 5 39 11v12c0 9-6.5 15.5-15 20C15.5 38.5 9 32 9 23V11L24 5Z" '
    'stroke="currentColor" stroke-width="1.6"/>'
    '<path d="m17 24 5 5 10-11" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


def render_source_amount(response: dict) -> None:
    """Promote a money value only when it exists in a successful tool result.

    This is display formatting, never policy lookup or reimbursement arithmetic.
    Answers and complete trace data remain visible even without a money headline.
    """
    if response["status"] != "answered":
        return
    for call in reversed(response["trace"]):
        if call["status"] != "ok" or call["result"]["status"] != "ok":
            continue
        data = call["result"]["data"]
        if call["function"] == "calculate_claim":
            key, label = "eligible_amount", "ESTIMATED ELIGIBLE AMOUNT"
        elif call["function"] == "lookup_policy":
            key, label = "limit", "POLICY LIMIT / PER CLAIM"
        else:
            continue
        value = data.get(key)
        if data.get("currency") != "MYR" or isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        try:
            if not math.isfinite(value) or value < 0:
                continue
        except OverflowError:
            continue
        # Dynamic text is escaped before entering our application-controlled HTML.
        st.markdown(
            f'<div class="money-result"><span class="quiet-label">{label}</span>'
            f'<div class="money-value"><span>MYR</span> {value:,.2f}</div>'
            f'<div class="source-label">From {escape(call["function"])} · '
            'returned tool data</div></div>',
            unsafe_allow_html=True,
        )
        break


def render_trace(record: dict | None) -> None:
    st.markdown('<div class="eyebrow">THE EVIDENCE</div>', unsafe_allow_html=True)
    st.subheader("Execution timeline")
    st.caption("A record of actual function requests and returned outcomes. Entries appear when the agent returns.")
    if record is None:
        st.info("No request assessed yet.")
        st.caption("Nothing is simulated. Example requests only fill the editor.")
        return
    if record["problem"]:
        st.warning("No validated execution trace available.")
        if record["response"] is not None:
            with st.expander("Inspect unvalidated agent response", expanded=True):
                st.caption("Diagnostic output only. This response failed the UI contract check.")
                try:
                    raw = json.dumps(record["response"], indent=2, allow_nan=False)
                except (TypeError, ValueError, OverflowError):
                    st.caption("The response could not be displayed as JSON. See the server terminal.")
                    LOGGER.error("Non-JSON response: %r", record["response"])
                else:
                    st.code(raw, language="json")
        return
    response = record["response"]
    trace = response["trace"]
    st.markdown(
        f'<div class="trace-summary"><span class="trace-count">{len(trace):02d}</span>'
        '<span>reported tool requests</span><span class="trace-note">Arguments + results, in full</span></div>',
        unsafe_allow_html=True,
    )
    if not trace:
        st.info("No tool call was requested.")
        st.caption("The agent's status and answer explain this outcome.")
    for index, call in enumerate(trace, start=1):
        # Rejected calls are displayed too; a function name is never executed here.
        with st.container(border=True, key=f"trace_call_{index}"):
            st.markdown(
                f'<div class="timeline-event"><span class="event-index">{index:02d}</span>'
                '<span class="quiet-label">TOOL REQUEST</span>'
                f'<span class="event-state state-{call["status"]}">{call["status"].upper()}</span></div>',
                unsafe_allow_html=True,
            )
            st.code(call["function"], language=None)
            renderer = {
                "ok": st.success,
                "unknown": st.warning,
                "invalid": st.warning,
                "blocked": st.error,
                "error": st.error,
            }[call["status"]]
            renderer(f'Tool status: {call["status"]}')
            arguments_col, result_col = st.columns([1, 1.25], gap="medium")
            with arguments_col:
                st.caption("ARGUMENTS")
                st.json(call["arguments"], expanded=True)
            with result_col:
                st.caption("COMPLETE RESULT")
                st.json(call["result"], expanded=True)
    with st.expander("Complete agent response"):
        st.json(response, expanded=True)


def main() -> None:
    st.set_page_config(page_title="ClaimGuard | Intelligence with accountability", page_icon="🛡️", layout="wide")
    css_path = ROOT / "assets" / "styles.css"
    if css_path.is_file():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

    with st.sidebar:
        st.markdown('<div class="brand"><span class="brand-icon">' + SHIELD + '</span><span>ClaimGuard<span class="brand-sub">INTELLIGENCE WITH ACCOUNTABILITY</span></span></div>', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-section">WORKSPACE</div><div class="sidebar-active"><span>◈</span> Claim assessment <span class="nav-arrow">↗</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-section">BUILT TO KNOW ITS LIMITS</div><div class="scope-item"><span>01</span> Read-only policy lookup</div><div class="scope-item"><span>02</span> Reimbursement estimates</div><div class="scope-item"><span>03</span> Visible tool execution</div>', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-callout"><span class="eyebrow">HUMANS HAVE THE FINAL SAY.</span><p>Advisory estimates only. Document verification and approval remain with authorised staff.</p></div>', unsafe_allow_html=True)
        if not (ROOT / "agent.py").is_file():
            st.warning("Agent backend not installed")
        st.button("Clear workspace", on_click=clear_assessment, width="stretch")
        st.markdown('<div class="sidebar-bottom"><span class="prototype-tag">SYNTHETIC POLICY DATA</span><p>Student demonstration.<br>Not official Universiti Malaya policies.</p><span>AUA–UM OSP 2026</span></div>', unsafe_allow_html=True)

    st.markdown('<div class="workspace-topline"><span>WORKSPACE <span class="breadcrumb-slash">/</span> EXPENSE ASSESSMENT</span><span class="read-only"><span></span> READ-ONLY PROTOTYPE</span></div>', unsafe_allow_html=True)
    st.markdown('<div class="hero"><div class="eyebrow">DECISION INTELLIGENCE. VISIBLE ACCOUNTABILITY.</div><h1>Confidence in the claim.<br><em class="hero-accent">Clarity in the decision.</em></h1><p>One expense. A grounded assessment. Every tool request in view.</p><div class="hero-tags"><span>MYR ONLY</span><span>ONE CLAIM AT A TIME</span><span>HUMAN APPROVAL REQUIRED</span></div></div>', unsafe_allow_html=True)

    left, right = st.columns([1, 1.18], gap="medium")
    with left:
        with st.container(border=True, key="request_panel"):
            st.markdown('<div class="panel-heading"><span class="eyebrow">YOUR REQUEST</span><span class="quiet-label">01 expense / request</span></div>', unsafe_allow_html=True)
            st.subheader("Let's look at your expense.")
            st.selectbox(
                "Start with an example",
                ["Write my own request", *EXAMPLES],
                key="example",
                on_change=select_example,
            )
            with st.form("assessment_form"):
                request = st.text_area(
                    "Describe one expense or ask a policy question",
                    key="request",
                    height=140,
                    placeholder="Include the category, amount and currency for a claim estimate.",
                )
                st.caption("Examples only fill the editor. Every assessment runs on submission.")
                submitted = st.form_submit_button("Assess request →", type="primary", width="stretch")
            if submitted:
                if not request.strip():
                    st.warning("Enter a request before starting an assessment.")
                else:
                    with st.spinner("Waiting for the agent response… First use may include model loading."):
                        st.session_state.assessment = assess(request.strip())
        st.caption("Please leave bank details and private financial records out of your request.")
    with right:
        with st.container(border=True, key="outcome_panel"):
            render_assessment(st.session_state.get("assessment"))
    record = st.session_state.get("assessment")
    if record:
        with st.expander("Request assessed"):
            st.text(record["request"])
    with st.container(border=True, key="trace_panel"):
        render_trace(record)
    st.markdown('<div class="workspace-footer"><span>ClaimGuard <span>Intelligence with accountability.</span></span><span>Estimates inform. People approve.</span></div>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()
