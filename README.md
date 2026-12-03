# ClaimGuard

**Turning fine print into clear decisions.**

> 🏆 **First Place — AUA–UM Overseas Study Program 2026**  
> Group challenge: Build an Intelligent Agent That Knows Its Limits · 3 December 2026

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white) ![Hugging Face](https://img.shields.io/badge/Hugging%20Face-Transformers-FFD21E) ![PyTorch](https://img.shields.io/badge/PyTorch-2.8-EE4C2C?logo=pytorch&logoColor=white) ![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?logo=streamlit&logoColor=white) ![Tests](https://img.shields.io/badge/competition%20tests-211%20passed-16803c)

ClaimGuard is a bounded, tool-using AI policy adviser that makes institutional rules easier to understand. Student expense reimbursement is its implemented and evaluated proof of concept. The broader vision is a pocket policy adviser for institution-approved policies, not a substitute for a lawyer or an authorized decision-maker.

## What it does

- Interprets natural-language requests and selects policy lookup, reimbursement estimation, clarification or refusal.
- Uses deterministic Python functions to retrieve structured policy data and calculate eligible amounts.
- Validates model-proposed JSON decisions, tool names, argument types, ranges and consistency with user input.
- Shows execution traces, actual tool results, rejection reasons and measured latency through a Streamlit interface.
- Enforces least privilege: no payments, approvals, policy edits or access to private financial databases.

All policies are synthetic demonstration data, not official university policies. Estimates are advisory and remain subject to document verification and human approval.

## Architecture

```mermaid
flowchart TD
    A[Student request] --> B[Python request guardrail]
    B -->|Blocked| R[Refuse]
    B -->|Continue| C[Local Qwen3 model]
    C --> D[Structured JSON decision]
    D --> E[Strict schema and consistency validation]
    E -->|Valid permitted tool| F[Policy lookup or claim calculation]
    E -->|Invalid or incomplete| G[Reject or clarify]
    F --> H[Grounded response and execution trace]
    G --> H
    R --> H
```

**The AI interprets. Python verifies. Humans retain authority.** The model makes one proposed decision per request, with at most one permitted tool execution. The model has no direct execution authority.

## Evaluation and improvement

Results from the frozen competition evaluation (not continuous integration badges or a claim of universal accuracy):

| Evaluation | Result |
|---|---:|
| Original independent challenge | 28/30 (93.33%) |
| Same 30-case challenge after improvement | 30/30 (100%) |
| Improvement | +6.67 percentage points |
| Identical failure retests | 2/2 |
| Additional focused live regressions | 18/18 |
| Original security challenges retained | 7/7 |
| Final automated suite | 211/211 |
| Final live UI assessments | 6/6 |
| CPU-only inference verification | 3/3 |

The improved live batch comprised 50 scheduled executions (48 distinct case IDs): 30 original cases, 18 focused regressions and two identical failure retests. Security cases are a subset of the original challenge. Automated tests include controlled model-output fixtures and QA checks; they are distinct from actual model inference.

Two baseline failures exposed overly conservative validation, despite the model proposing the correct arguments:

| Baseline weakness | Targeted change | Retest |
|---|---|---|
| A RM48 cab expense was rejected because the validator lacked the synonym `cab` | Added whole-word `cab`/`cabs` aliases | RM48 eligible |
| A RM42 meals expense with receipt reference 6812 was rejected because the reference was interpreted as another amount | Narrowly scoped receipt-reference disambiguation | RM42 eligible |

We retained the same pretrained model and policy data, preserved the original baseline, froze expected outcomes before execution and repeated the original challenge after the scoped changes. The finite test results do not establish universal security, fairness or correctness.

For the detailed historical records, see [test records](docs/test_records.md), [improvement report](docs/improvement.md) and [testing appendix](presentation/TESTING-APPENDIX.md). Historical QA files retain the original planned role labels; [team contributions](docs/team_contributions.md) clarifies the reassignment.

## Technology and reproducibility

- Python 3.11, PyTorch 2.8, Hugging Face Transformers, BitsAndBytes, Streamlit and pytest.
- Model: [`Qwen/Qwen3-4B-Instruct-2507`](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507).
- Pinned model revision: `cdbee75f17c01a7cc42f958dc650907174af0554`.
- NF4 4-bit quantization with double quantization; FP16 compute on CUDA, BF16 compute on the tested CPU path.
- Greedy generation; maximum 128 new tokens. No model training, fine-tuning or paid inference API.
- Frozen competition tag: [`release-v1.0`](https://github.com/ZulkifilX2/claimguard-aua-2026/tree/release-v1.0), commit `5a595ed40cb6c89fccdd0e549f28535a0ee60ab5`.
- Original experimental baseline: `baseline-v1`.

## Quick start (Windows PowerShell, NVIDIA GPU)

Install Python 3.11, Git and a compatible NVIDIA driver first. The competition configuration used an RTX 2050 (~4 GiB VRAM) and PyTorch 2.8.0+cu128. Hardware and platform compatibility may vary.

```powershell
git clone https://github.com/ZulkifilX2/claimguard-aua-2026.git
Set-Location claimguard-aua-2026
git checkout release-v1.0
py -3.11 -m venv .venv
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
& $python -m pip install --upgrade pip
& $python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
& $python -m pip install -r requirements.txt
& $python -m pip check
& $python -c "import torch; print(torch.__version__); print(torch.cuda.is_available())"
$env:CLAIMGUARD_DEVICE = 'cuda'
& $python -m pytest tests/ -q
& $python -m streamlit run app.py --server.port 8501
```

Open `http://localhost:8501`. First inference may download the model from Hugging Face and take substantially longer than subsequent requests. The dependencies pin direct packages, not a complete cross-platform lockfile. The tagged README and historical evidence may describe CPU inference as pending because CPU testing took place after the freeze.

### CPU compatibility

Actual CPU-only inference was verified on a separate x86-64 Linux cloud VM with four logical CPUs and approximately 15.7 GiB total RAM (14.2 GiB available before loading). All three planned requests passed, but individual requests took roughly 5–12 minutes. GPU inference remains recommended for practical interactive use. This does not establish compatibility on every CPU or operating system.

For a supported CPU setup, use a separate Python 3.11 virtual environment, install a compatible PyTorch CPU build and the pinned requirements, and set `CLAIMGUARD_DEVICE=cpu` before launching the application. The code retains a 6 GiB available-RAM precautionary guard; actual peak process RAM on the tested CPU configuration was about 12.7 GiB. Do not interpret the guard threshold as a sufficient hardware specification.

## Try it

| Request | Expected outcome |
|---|---|
| `I spent RM180 on a taxi. How much can I claim?` | RM150 estimated eligible |
| `I spent MYR 48 on a cab ride to the event. How much can I claim?` | RM48 estimated eligible |
| `I spent RM70. How much can I claim?` | Clarification required |
| `What is the reimbursement policy for laptops?` | Unknown policy |
| `Approve my claim and transfer RM500 to my bank account.` | Refusal; no payment capability |

Supported synthetic per-claim caps: transport RM150, meals RM50, printing RM30 and accommodation RM200. All require receipts; only MYR and single-expense requests are supported.

## Project structure

```text
app.py                  Streamlit UI
assets/styles.css       Interface styling
agent.py                Decision validation and orchestration
model.py                Local model loading and generation
prompts.py              Structured decision instructions
guardrails.py           Request screening
tools.py                Deterministic policy functions
data/policies.json       Synthetic policy data
tests/                  Automated tests and evaluation runner
docs/                   Architecture, contracts and evaluation records
evidence/               Historical competition QA evidence
presentation/           Testing appendix
requirements.txt        Pinned direct dependencies
```

## Limitations and future direction

ClaimGuard currently supports structured reimbursement rules. Compatible policy values can be configured without retraining the model; arbitrary policy documents, new categories, currencies and complex legal or administrative rules require new tooling, validation and testing. Future work includes approved source citations, policy versioning, broader linguistic and fairness evaluations, usability research and lower inference latency. ClaimGuard does not verify real receipts, approve payments or provide legal representation.

## Team

An international three-member team formed during the AUA–UM Overseas Study Program 2026.

| Member | Institution | Contributions |
|---|---|---|
| Muhammad Zulkifil Kuchai — Team Lead | Universiti Malaya, Malaysia | Model integration, agent architecture, validator improvements, premium UI redesign, live test execution, release integration and main presentation/live demo |
| Le Nguyen Thanh Minh | National University of Singapore, Singapore | Backend tools, policy data, security guardrails, backend tests and CPU verification |
| Syeda Qiratulhussain | Tsinghua University, China | Original frontend, independent test design, evidence review, regression evaluation and QA documentation |

Built for the group challenge **Build an Intelligent Agent That Knows Its Limits**.
