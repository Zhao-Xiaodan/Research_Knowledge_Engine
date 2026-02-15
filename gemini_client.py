"""Shared Gemini API client with auto-fallback across models when rate-limited."""

import time

from google import genai
from google.genai import types as genai_types

import config

_client = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def generate(
    contents,
    system_instruction: str | None = None,
    temperature: float = 0.3,
    response_mime_type: str | None = None,
) -> str:
    """Call Gemini with auto-fallback across models on rate limit.

    Returns the response text.
    """
    client = _get_client()
    models_to_try = [config.LLM_MODEL] + config.LLM_FALLBACK_MODELS

    gc = genai_types.GenerateContentConfig(temperature=temperature)
    if system_instruction:
        gc.system_instruction = system_instruction
    if response_mime_type:
        gc.response_mime_type = response_mime_type

    last_error = None
    for model in models_to_try:
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=gc,
            )
            return response.text
        except Exception as e:
            err_str = str(e)
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                print(f"    [{model}] rate limited, trying next model...")
                last_error = e
                continue
            else:
                raise

    # All models exhausted — wait and retry primary model once
    print("    All models rate-limited. Waiting 60s for quota reset...")
    time.sleep(60)
    try:
        response = client.models.generate_content(
            model=config.LLM_MODEL,
            contents=contents,
            config=gc,
        )
        return response.text
    except Exception:
        raise last_error
