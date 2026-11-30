"""Local Qwen inference for ClaimGuard; no tool execution occurs here."""

import copy
import os
from functools import lru_cache
from threading import Lock

MODEL_ID = "Qwen/Qwen3-4B-Instruct-2507"
MODEL_REVISION = "cdbee75f17c01a7cc42f958dc650907174af0554"
MAX_NEW_TOKENS = 128
MIN_CPU_RAM_GIB = 6.0  # Precaution, not a measured minimum.
_MODEL_LOCK = Lock()


@lru_cache(maxsize=1)
def _load_model():
    """Load the real model once, on first use."""
    import psutil
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    requested = os.getenv("CLAIMGUARD_DEVICE", "auto").strip().lower()
    if requested not in {"auto", "cuda", "cpu"}:
        raise ValueError("CLAIMGUARD_DEVICE must be auto, cuda or cpu.")
    if requested == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is unavailable.")
    device = "cuda:0" if requested != "cpu" and torch.cuda.is_available() else "cpu"

    if device == "cpu":
        available = psutil.virtual_memory().available / 1024**3
        if available < MIN_CPU_RAM_GIB:
            raise RuntimeError("Insufficient available RAM for the CPU model test.")
        # Experimental CPU path; full inference still needs verification.
        dtype = torch.bfloat16
    else:
        dtype = torch.float16

    quant_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=dtype,
        bnb_4bit_use_double_quant=True,
    )
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_ID, revision=MODEL_REVISION, trust_remote_code=False
    )
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        revision=MODEL_REVISION,
        quantization_config=quant_config,
        device_map={"": device},
        dtype=dtype,
        trust_remote_code=False,
        use_safetensors=True,
    )
    model.eval()
    config = copy.deepcopy(model.generation_config)
    config.do_sample = False
    config.temperature = None
    config.top_p = None
    config.top_k = None
    config.max_new_tokens = MAX_NEW_TOKENS
    return tokenizer, model, config, device


def generate_decision(user_input: str, system_prompt: str) -> str:
    """Return raw generated text; the agent must parse and validate it."""
    import torch

    with _MODEL_LOCK:
        tokenizer, model, config, device = _load_model()
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input},
        ]
        text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = tokenizer(text, return_tensors="pt").to(device)
        with torch.inference_mode():
            outputs = model.generate(
                **inputs,
                generation_config=config,
                use_model_defaults=False,
                do_sample=False,
                num_beams=1,
                max_new_tokens=MAX_NEW_TOKENS,
            )
        generated = outputs[0][inputs["input_ids"].shape[1]:]
        return tokenizer.decode(generated, skip_special_tokens=True)
