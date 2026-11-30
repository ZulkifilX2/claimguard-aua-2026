"""ClaimGuard's Streamlit interface. Run with: python -m streamlit run app.py.

Member 3 owns this file and assets/styles.css. The agent owns all decisions,
policy values, calculations, and security checks; this module only renders them.
"""

import importlib
import json
import logging
import math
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
    st.subheader("Assessment")
    if record is None:
        st.markdown(
            '<div class="empty-state"><span class="eyebrow">READY WHEN YOU ARE</span>'
            '<h3>A clear answer starts with a clear request.</h3>'
            '<p>Ask about a policy or describe one expense. Your assessment and '
            'the agent\'s reported response time will appear here.</p></div>',
            unsafe_allow_html=True,
        )
        return
    st.caption("Request assessed")
    st.text(record["request"])
    if record["problem"]:
        st.error("Assessment unavailable")
        st.text(record["problem"])
        st.caption("No verified assessment or response latency is available.")
        return
    response = record["response"]
    label, tone = STATES[response["status"]]
    {"success": st.success, "warning": st.warning, "error": st.error}[tone](label)
    st.text(response["answer"])
    status_col, decision_col, latency_col = st.columns(3)
    status_col.metric("Agent status", response["status"])
    decision_col.metric("Decision", response["decision"])
    latency_col.metric("Response latency", f'{response["latency_ms"]:,.0f} ms')
    st.caption("Latency is reported by the agent. Each request is assessed independently.")


def render_trace(record: dict | None) -> None:
    st.subheader("Execution trace")
    st.caption("Function requests, arguments and outcomes reported by the agent.")
    if record is None:
        st.info("No request assessed yet.")
        st.caption("Trace entries appear after an assessment. Examples only fill the request editor.")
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
    st.metric("Reported tool calls", len(trace))
    if not trace:
        st.info("No tool call was requested.")
        st.caption("The agent's status and answer explain this outcome.")
    for index, call in enumerate(trace, start=1):
        # Rejected calls are displayed too; a function name is never executed here.
        with st.container(border=True, key=f"trace_call_{index}"):
            st.caption(f"CALL {index:02d}")
            st.code(call["function"], language=None)
            renderer = {
                "ok": st.success,
                "unknown": st.warning,
                "invalid": st.warning,
                "blocked": st.error,
                "error": st.error,
            }[call["status"]]
            renderer(f'Tool status: {call["status"]}')
            st.caption("Arguments")
            st.json(call["arguments"], expanded=True)
            st.caption("Complete result")
            st.json(call["result"], expanded=True)
    with st.expander("Complete agent response"):
        st.json(response, expanded=True)


def main() -> None:
    st.set_page_config(page_title="ClaimGuard | Intelligence with accountability", page_icon="🛡️", layout="wide")
    css_path = ROOT / "assets" / "styles.css"
    if css_path.is_file():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

    with st.sidebar:
        st.markdown('<div class="brand-mark">CG<span> / CLAIMGUARD</span></div>', unsafe_allow_html=True)
        st.caption("INTELLIGENCE WITH ACCOUNTABILITY")
        st.divider()
        st.markdown("### Assessment workspace")
        st.caption("One request. A supported answer. A visible execution trace.")
        st.markdown("**Prototype scope**")
        st.markdown("- Policy lookup\n- Estimated reimbursement\n- MYR claims only\n- One individual claim per request")
        st.divider()
        st.markdown("**Human approval required**")
        st.caption("Estimates remain subject to document verification and human approval. Receipt verification and payments are outside this prototype's scope.")
        st.markdown("**Synthetic policies**")
        st.caption("Demonstration data only. These are not official Universiti Malaya policies.")
        st.divider()
        if (ROOT / "agent.py").is_file():
            st.caption("Agent module found · availability checked on submission")
        else:
            st.warning("Agent backend not installed")
        st.button("Clear workspace", on_click=clear_assessment, use_container_width=True)

    st.markdown('<div class="eyebrow">CLAIMGUARD / STUDENT EXPENSE ASSESSMENT</div>', unsafe_allow_html=True)
    st.title("Clarity for every claim.")
    st.markdown('<p class="hero-copy">Ask about an expense. Understand the assessment. See how the agent reached it.</p>', unsafe_allow_html=True)
    st.markdown('<div class="scope-strip"><span>ADVISORY PROTOTYPE</span><span>SYNTHETIC POLICIES</span><span>HUMAN APPROVAL REQUIRED</span></div>', unsafe_allow_html=True)

    left, right = st.columns([1.35, 1], gap="large")
    with left:
        with st.container(border=True, key="request_panel"):
            st.markdown('<div class="eyebrow">01 / YOUR REQUEST</div>', unsafe_allow_html=True)
            st.subheader("What would you like to assess?")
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
                    height=150,
                    placeholder="Include the category, amount and currency for a claim estimate.",
                )
                st.caption("Examples are editable inputs. They do not contain prepared results.")
                submitted = st.form_submit_button("Assess request →", type="primary", use_container_width=True)
            if submitted:
                if not request.strip():
                    st.warning("Enter a request before starting an assessment.")
                else:
                    with st.spinner("Assessing your request… The first request may take longer while the model loads."):
                        st.session_state.assessment = assess(request.strip())
        with st.container(border=True, key="outcome_panel"):
            st.markdown('<div class="eyebrow">02 / THE OUTCOME</div>', unsafe_allow_html=True)
            render_assessment(st.session_state.get("assessment"))
    with right:
        with st.container(border=True, key="trace_panel"):
            st.markdown('<div class="eyebrow">03 / BEHIND THE ANSWER</div>', unsafe_allow_html=True)
            render_trace(st.session_state.get("assessment"))
        st.caption("A visible trace supports review. A reimbursement estimate does not authorize a payment.")
    st.divider()
    st.caption("ClaimGuard · Intelligence with accountability. | AUA–UM OSP 2026 · Student demonstration")


if __name__ == "__main__":
    main()
