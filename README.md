# ClaimGuard

**Intelligence with accountability.** A student expense reimbursement advisory agent built for AUA-UM OSP 2026.

ClaimGuard retrieves synthetic reimbursement policies, estimates eligible amounts, asks for missing information, and refuses unsupported actions. It does not approve or pay claims, verify receipts, access private financial records, or modify policy. The policies are demonstration data, not official Universiti Malaya policies. All estimates remain subject to document verification and human approval.

## Architecture

`app.py` → `agent.run_agent()` → request guardrail → local Qwen3 decision → strict JSON and consistency validation → `execute_tool()` → policy lookup or calculation → grounded response and execution trace.

The LLM selects whether and which tool to request. Python controls execution and financial arithmetic. Rejected tool requests remain visible in the trace. No model training, fine-tuning or paid inference API is required.

## Setup

Use Python 3.11 and Git. Repository access is required because the repository is private. From a Windows CMD terminal:

```cmd
git clone https://github.com/ZulkifilX2/claimguard-aua-2026.git
cd claimguard-aua-2026
git checkout feature/agent-core
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
```

### NVIDIA GPU (verified configuration)

The lead tested an RTX 2050 with PyTorch 2.8.0+cu128. Use a compatible NVIDIA driver and enough available VRAM. Install the matching PyTorch build before the remaining direct dependencies:

```cmd
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements.txt
python -m pip check
python -c "import torch; print(torch.__version__); print('CUDA:', torch.cuda.is_available())"
set CLAIMGUARD_DEVICE=cuda
```

The CUDA check must be True for this configuration. The dependency file pins direct packages; it is not a complete cross-platform environment lock. Fresh-machine installation has not yet been independently verified.

### CPU (experimental; full inference not verified)

On a supported CPU platform, use a compatible CPU PyTorch build and install the remaining requirements. For Windows x86-64, the candidate CPU installation command is:

```cmd
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
set CLAIMGUARD_DEVICE=cpu
```

Use a separate virtual environment for CPU testing. The experimental path uses NF4 quantization with BF16 compute and requires at least 6 GiB available RAM as a precautionary software check, not a measured minimum. A small CPU NF4 quantization/dequantization check passed; full-model CPU generation remains outstanding. Do not assume compatibility with other CPU architectures or macOS. The default device setting is `auto` (CUDA if available, otherwise CPU).

## Run and test

```cmd
python -m pytest tests/ -q
python -m streamlit run app.py
```

Open the local URL printed by Streamlit (normally http://localhost:8501). First use downloads the model from Hugging Face if not already cached; allow sufficient disk space and internet access. Model loading may be slow. Warm up with a real policy request before a presentation and keep the same server running.

Example: `I spent RM180 on a taxi. How much can I claim?` Expected estimate: RM150, with a receipt required. The live UI displays the actual response, arguments, tool result and latency.

## Model

- Model: `Qwen/Qwen3-4B-Instruct-2507`
- Revision: `cdbee75f17c01a7cc42f958dc650907174af0554`
- GPU: 4-bit NF4, double quantization, FP16 compute
- Greedy generation, maximum 128 new tokens
- Prompt: V4, stored in `prompts.py`

## Synthetic policy limits

| Category | Per-claim maximum | Receipt required |
|---|---:|---|
| Transport | RM150 | Yes |
| Meals | RM50 | Yes |
| Printing | RM30 | Yes |
| Accommodation | RM200 | Yes |

MYR only; one expense per request. The eligible estimate is the lesser of the requested amount and the policy limit. Unknown expenses must not receive invented limits.

## Development verification

The lead's Windows Python 3.11 GPU environment passed 176 automated backend/agent tests and six live terminal and six live frontend assessment cases. The automated agent tests use controlled model-output fixtures; they do not measure live model accuracy. These are development checks, not the independent competition challenge results.

Known limitations include imperfect natural-language interpretation, conservative category consistency checks, incomplete request-level guardrail coverage, and variable inference latency. Full CPU inference is outstanding. The independent evaluation and improvement evidence must be recorded separately using actual results.

## Project files

- `app.py`, `assets/styles.css`: Streamlit interface
- `agent.py`, `model.py`, `prompts.py`: AI agent and local model
- `guardrails.py`, `tools.py`, `data/policies.json`: deterministic backend
- `tests/`: automated tests
- `docs/contracts.md`, `docs/agent_design.md`: shared contract and architecture
- `evidence/`, `presentation/`: evaluation and presentation assets
