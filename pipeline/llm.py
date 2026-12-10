"""Gemini JSON generation with bounded retries and model fallback."""
import json, random, time
import requests
import config
MODEL_CANDIDATES = ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemini-2.5-flash-lite', 'gemini-2.5-flash']
MAX_RETRIES = 4
_LAST_WORKING = None
_UNAVAILABLE = set()
def _extract_json(text):
    start, end = text.find('{'), text.rfind('}')
    if start < 0 or end < start:
        raise ValueError('Missing JSON object')
    return json.loads(text[start:end+1])
def ask_json(system, user_prompt):
    global _LAST_WORKING
    key = config.env('GEMINI_API_KEY')
    if not key:
        raise RuntimeError('GEMINI_API_KEY is missing')
    headers = {'x-goog-api-key': key}
    payload = {'systemInstruction': {'parts': [{'text': system}]}, 'contents': [{'parts': [{'text': user_prompt}]}], 'generationConfig': {'temperature': 0.3, 'responseMimeType': 'application/json'}}
    for model in dict.fromkeys([_LAST_WORKING, config.LLM_MODEL, *MODEL_CANDIDATES]):
        if not model or model in _UNAVAILABLE:
            continue
        for attempt in range(1, MAX_RETRIES+1):
            print(f"Requesting '{model}' (Attempt {attempt}/{MAX_RETRIES})...", flush=True)
            try:
                response = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent', headers=headers, json=payload, timeout=120)
                status = response.status_code
                if status in (401, 403):
                    raise RuntimeError(f'Gemini authentication/permission error: HTTP {status}')
                if status == 404:
                    _UNAVAILABLE.add(model)
                if status not in (200, 408, 429, 500, 502, 503, 504):
                    print(f'HTTP {status}; trying next model', flush=True)
                    break
                if status == 200:
                    parts = response.json()['candidates'][0]['content']['parts']
                    result = _extract_json(''.join(p.get('text','') for p in parts if not p.get('thought')))
                    _LAST_WORKING = model
                    return result
                print(f'HTTP {status}', flush=True)
            except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
                print(f'Gemini response failure: {type(exc).__name__}', flush=True)
            if attempt < MAX_RETRIES:
                time.sleep(10 * 2**(attempt-1) + random.uniform(0,3))
    raise RuntimeError('All Gemini model candidates failed after retries')
