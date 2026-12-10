
"""Gemini LLM wrapper with model fallback and automatic retries."""

import json
import re
import time
import random
import requests
import config

MODEL_CANDIDATES = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
]

MAX_RETRIES = 4
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


def _extract_json(text: str) -> dict:
    cleaned = text.strip()

    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start != -1 and end > start:
        cleaned = cleaned[start:end + 1]

    return json.loads(cleaned)


def _retry_wait(attempt):
    return min(120, 10 * (2 ** (attempt - 1))) + random.uniform(0, 3)


def ask_json(system: str, user_prompt: str) -> dict:
    api_key = config.env("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing.")

    preferred = config.LLM_MODEL

    models = list(dict.fromkeys(
        [preferred] + MODEL_CANDIDATES
    ))
    models = [model for model in models if model]

    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }

    payload = {
        "systemInstruction": {
            "parts": [{"text": system}]
        },
        "contents": [
            {"parts": [{"text": user_prompt}]}
        ],
        "generationConfig": {
            "temperature": 0.3,
            "responseMimeType": "application/json",
        },
    }

    for model in models:

        url = (
            "https://generativelanguage.googleapis.com"
            f"/v1beta/models/{model}:generateContent"
        )

        for attempt in range(1, MAX_RETRIES + 1):

            try:
                print(
                    f"Requesting '{model}' "
                    f"(Attempt {attempt}/{MAX_RETRIES})...",
                    flush=True,
                )

                resp = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=120,
                )

                if resp.status_code in (401, 403):
                    raise RuntimeError(
                        f"Gemini authentication or permission "
                        f"error: HTTP {resp.status_code}"
                    )

                if resp.status_code in (400, 404):
                    print(
                        f"[Info] '{model}' rejected request "
                        f"(HTTP {resp.status_code}). "
                        "Trying next model...",
                        flush=True,
                    )
                    break

                if resp.status_code in RETRYABLE_STATUS:

                    if attempt < MAX_RETRIES:
                        wait = _retry_wait(attempt)

                        print(
                            f"[Warning] '{model}' returned "
                            f"HTTP {resp.status_code}. "
                            f"Retrying in {wait:.1f}s...",
                            flush=True,
                        )

                        time.sleep(wait)
                        continue

                    print(
                        f"[Warning] Retries exhausted for '{model}'.",
                        flush=True,
                    )
                    break

                resp.raise_for_status()

                data = resp.json()

                raw_text = data["candidates"][0][
                    "content"
                ]["parts"][0]["text"]

                parsed = _extract_json(raw_text)

                print(
                    f"Solution successfully generated using '{model}'!",
                    flush=True,
                )

                return parsed

            except (
                KeyError,
                IndexError,
                json.JSONDecodeError,
                TypeError,
            ):
                print(
                    f"[Warning] Invalid response from '{model}'.",
                    flush=True,
                )

            except requests.HTTPError as e:
                status = (
                    e.response.status_code
                    if e.response is not None
                    else "unknown"
                )

                print(
                    f"[Warning] HTTP error {status} on '{model}'.",
                    flush=True,
                )
                break

            except requests.RequestException as e:
                print(
                    f"[Warning] Network error on '{model}': "
                    f"{type(e).__name__}",
                    flush=True,
                )

            if attempt < MAX_RETRIES:
                wait = _retry_wait(attempt)
                print(f"Retrying in {wait:.1f}s...", flush=True)
                time.sleep(wait)

    raise RuntimeError(
        "All Gemini model candidates failed after automatic retries."
    )
