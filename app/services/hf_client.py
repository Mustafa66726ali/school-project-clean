import os
import json
import re
from typing import Any, Dict, Optional

import urllib.request

def _env(name: str, default: str = '') -> str:
    try:
        v = os.getenv(name)
        return (v or default).strip()
    except Exception:
        return default

# Default to a reasonable open-instruct model endpoint if user sets only model id
# Example: set HUGGINGFACE_API_URL=https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.3

def _do_http_json(url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None, timeout: int = 30) -> Dict[str, Any]:
    body = json.dumps(payload).encode('utf-8')
    headers = headers or {}
    req = urllib.request.Request(url, data=body, headers=headers, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode('utf-8')
        try:
            return json.loads(raw)
        except Exception:
            return {"raw": raw}

def _build_prompt(query: str, locale: str = 'ar') -> str:
    # Instruct the model to output STRICT JSON for robust parsing
    lang = 'Arabic' if locale.startswith('ar') else 'English'
    return (
        f"You are a math tutor. Understand the problem and output ONLY valid JSON (no code fences).\n"
        f"The JSON schema is: {{\n"
        f"  \"mathjs\": string,    // an expression or equation formatted for MathJS, avoid unsupported symbols\n"
        f"  \"sympy\": string,     // a Python/SymPy expression (if feasible)\n"
        f"  \"result\": string,    // final numeric or symbolic result\n"
        f"  \"steps_{'ar' if locale.startswith('ar') else 'en'}\": string // student-friendly steps in {lang}\n"
        f"}}\n\n"
        f"Guidelines:\n"
        f"- Prefer explicit operators: use * for multiplication, ^ for power.\n"
        f"- Use sqrt(), sin(), cos(), tan(), log(), ln(), exp() when needed.\n"
        f"- For equations, use == between LHS and RHS. For systems, provide a single combined expression if possible, or main target equation.\n"
        f"- Avoid implicit multiplication and unicode symbols.\n"
        f"- Keep numbers as decimals where appropriate.\n\n"
        f"Problem:\n{query}\n\n"
        f"Respond now with ONLY the JSON."
    )

def _sanitize_json_text(text: str) -> str:
    # Remove code fences or stray text if any model ignores instruction
    text = text.strip()
    if text.startswith('```'):
        text = re.sub(r"^```[a-zA-Z]*", '', text).strip()
        if text.endswith('```'):
            text = text[:-3].strip()
    # Heuristic: find first { ... } block
    m = re.search(r"\{[\s\S]*\}$", text)
    if m:
        return m.group(0).strip()
    return text

class HFMathClient:
    @staticmethod
    def available() -> bool:
        return bool(_env('HUGGINGFACE_API_URL') and _env('HUGGINGFACE_API_KEY'))

    @staticmethod
    def solve(query: str, locale: str = 'ar') -> Dict[str, Any]:
        HF_API_URL = _env('HUGGINGFACE_API_URL')
        HF_API_KEY = _env('HUGGINGFACE_API_KEY')
        if not HF_API_URL or not HF_API_KEY:
            return {
                'success': False,
                'error': 'Hugging Face API URL or API key not configured. Set HUGGINGFACE_API_URL and HUGGINGFACE_API_KEY.'
            }

        headers = {
            'Authorization': f'Bearer {HF_API_KEY}',
            'Content-Type': 'application/json',
        }
        prompt = _build_prompt(query, locale)

        payload: Dict[str, Any] = {
            # For text-generation style endpoints
            'inputs': prompt,
            'parameters': {
                'max_new_tokens': 512,
                'temperature': 0.2,
                'return_full_text': False,
            }
        }

        try:
            resp = _do_http_json(HF_API_URL, payload, headers=headers, timeout=60)
            # Common HF responses: list with dicts under 'generated_text' OR plain dict
            if isinstance(resp, list) and resp and isinstance(resp[0], dict):
                gen = resp[0].get('generated_text') or resp[0].get('text') or json.dumps(resp[0])
            elif isinstance(resp, dict):
                gen = resp.get('generated_text') or resp.get('text') or resp.get('raw') or json.dumps(resp)
            else:
                gen = json.dumps(resp)

            cleaned = _sanitize_json_text(gen)
            try:
                data = json.loads(cleaned)
            except Exception:
                # last resort: attempt to find a JSON object inside
                try:
                    start = cleaned.find('{')
                    end = cleaned.rfind('}')
                    if start != -1 and end != -1 and end > start:
                        data = json.loads(cleaned[start:end+1])
                    else:
                        data = {}
                except Exception:
                    data = {}

            mathjs = (data.get('mathjs') or '').strip()
            sympy_expr = (data.get('sympy') or '').strip()
            result = (data.get('result') or '').strip()
            steps = (data.get(f"steps_{'ar' if locale.startswith('ar') else 'en'}") or '').strip()

            return {
                'success': True,
                'mathjs': mathjs,
                'sympy': sympy_expr,
                'result': result,
                'steps': steps,
                'raw': resp,
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'HF request failed: {e}',
            }


class LocalMathClient:
    _pipe = None
    _model_name = None

    @staticmethod
    def available() -> bool:
        return bool(_env('LOCAL_LLM_MODEL'))

    @staticmethod
    def _ensure_pipeline():
        if LocalMathClient._pipe is not None:
            return LocalMathClient._pipe
        try:
            from transformers import pipeline
        except ImportError as e:
            import sys
            python_path = sys.executable
            site_packages = [p for p in sys.path if 'site-packages' in p]
            error_msg = (
                f'transformers not installed in current Python environment.\n'
                f'Python executable: {python_path}\n'
                f'Site-packages paths: {site_packages[:2]}\n'
                f'Install with: {python_path} -m pip install transformers accelerate safetensors torch --upgrade'
            )
            raise RuntimeError(error_msg) from e
        except Exception as e:
            raise RuntimeError(f'transformers import failed: {e}') from e

        # Lazy import torch only to select device if possible
        model_name = _env('LOCAL_LLM_MODEL')
        device_pref = _env('LOCAL_LLM_DEVICE', 'cpu').lower()
        device = 0 if device_pref in ('cuda', 'gpu') else -1
        try:
            # Auto device if CUDA available
            import torch  # noqa: F401
            if device_pref == 'cuda':
                device = 0
        except Exception:
            device = -1

        # Try text2text-generation first (for T5/FLAN models), fallback to text-generation
        try:
            LocalMathClient._pipe = pipeline(
                task='text2text-generation',
                model=model_name,
                device=device,
            )
        except Exception:
            # Fallback to text-generation for GPT-style models
            LocalMathClient._pipe = pipeline(
                task='text-generation',
                model=model_name,
                device=device,
            )
        LocalMathClient._model_name = model_name
        return LocalMathClient._pipe

    @staticmethod
    def solve(query: str, locale: str = 'ar') -> Dict[str, Any]:
        # Recreate pipeline if model changed at runtime
        model_name = _env('LOCAL_LLM_MODEL')
        if LocalMathClient._pipe is None or LocalMathClient._model_name != model_name:
            LocalMathClient._pipe = None
            LocalMathClient._model_name = None
        pipe = LocalMathClient._ensure_pipeline()
        prompt = _build_prompt(query, locale)
        try:
            # Different parameters for different model types
            if hasattr(pipe, 'task') and pipe.task == 'text2text-generation':
                # For T5/FLAN models - simpler parameters
                gen = pipe(prompt, max_length=512, do_sample=False)
            else:
                # For GPT-style models
                gen = pipe(
                    prompt,
                    max_new_tokens=512,
                    do_sample=False,
                    temperature=0.2,
                    return_full_text=False,
                )
            
            # Handle different response formats
            if isinstance(gen, list) and gen and isinstance(gen[0], dict):
                text = gen[0].get('generated_text') or gen[0].get('text') or json.dumps(gen[0])
            elif isinstance(gen, list) and gen:
                text = str(gen[0])
            else:
                text = str(gen)
            cleaned = _sanitize_json_text(text)
            data = {}
            try:
                data = json.loads(cleaned)
            except Exception:
                # Try to find JSON in text
                start = cleaned.find('{')
                end = cleaned.rfind('}')
                if start != -1 and end != -1 and end > start:
                    try:
                        data = json.loads(cleaned[start:end+1])
                    except Exception:
                        data = {}

            mathjs = (data.get('mathjs') or '').strip()
            sympy_expr = (data.get('sympy') or '').strip()
            result = (data.get('result') or '').strip()
            steps = (data.get(f"steps_{'ar' if locale.startswith('ar') else 'en'}") or '').strip()

            # If no structured data was extracted, create fallback response
            if not mathjs and not result and not steps:
                # Use the raw model output as steps and try to extract math
                raw_text = text.strip()
                if raw_text:
                    steps = f"الذكاء الاصطناعي يقترح: {raw_text}"
                    # Try to extract simple equations from the query
                    if '=' in query:
                        mathjs = query.replace(' ', '')
                        result = "يرجى التحقق من الحل يدوياً"
                    else:
                        mathjs = query
                        result = "تعبير رياضي"
                else:
                    steps = "لم يتمكن النموذج من تقديم حل واضح"
                    mathjs = query
                    result = "غير محدد"

            return {
                'success': True,
                'mathjs': mathjs,
                'sympy': sympy_expr,
                'result': result,
                'steps': steps,
                'raw': gen,
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'Local model request failed: {e}',
            }
