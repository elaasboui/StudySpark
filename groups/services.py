import os
import logging
from typing import Tuple, Optional, Any

import requests
from django.conf import settings

try:
    import google.generativeai as genai
except Exception:  # package may not be installed yet during initial read
    genai = None


logger = logging.getLogger(__name__)


def _get_env(name: str, default: str = "") -> str:
    return getattr(settings, name, None) or os.environ.get(name, default)


def gemini_suggest(kind: str, field: str, topic: str) -> str:
    """Return a short suggestion from Google Gemini for the given context.

    kind: 'group' | 'post' | 'question'
    field: 'name' | 'description' | 'body' | 'content'
    topic: free text entered by user (subject, level, tags, etc.)
    """
    api_key = _get_env('GEMINI_API_KEY')
    model_name = _get_env('GEMINI_MODEL', 'gemini-2.5-flash')
    if not api_key:
        return ""  # no suggestion without key

    try:
        if genai is None:
            return ""
        genai.configure(api_key=api_key)
        # Handle different model name formats
        if model_name.startswith('models/'):
            model = genai.GenerativeModel(model_name)
        elif model_name.startswith('gemini'):
            model = genai.GenerativeModel(f'models/{model_name}')
        else:
            model = genai.GenerativeModel(model_name)

        system = (
            "Tu es un assistant qui propose des idées courtes, utiles et non offensantes. "
            "Réponds uniquement par le contenu suggéré, sans préambule."
        )

        if kind == 'group' and field == 'name':
            prompt = f"Propose un nom accrocheur et court pour un groupe d'étude. Contexte: {topic}. 5 mots maximum."
        elif kind == 'group' and field in ('description',):
            prompt = (
                "Rédige en 3-4 phrases une description motivante d'un groupe d'étude, avec objectifs, activités et ton positif. "
                f"Contexte: {topic}."
            )
        else:
            # post or question body/content
            prompt = (
                "Rédige un court message bienveillant et pertinent (3-5 phrases) pour une publication/une question d'étude. "
                f"Contexte: {topic}."
            )

        response = model.generate_content([system, prompt])
        text = (response.text or "").strip()
        # Keep it concise
        return text[:1200]
    except Exception as e:
        logger.warning("Gemini suggest failed: %s", e)
        # Try with default model as fallback
        try:
            model = genai.GenerativeModel('models/gemini-1.5-flash')
            response = model.generate_content([system, prompt])
            text = (response.text or "").strip()
            return text[:1200]
        except Exception as fallback_e:
            logger.warning("Gemini fallback also failed: %s", fallback_e)
            return ""


def _moderate_with_content_safety(text: str, key: str, endpoint: str) -> Tuple[bool, dict]:
    """Fallback to Azure AI Content Safety Text Analyze API.

    Uses categories Hate, SelfHarm, Sexual, Violence and blocks if severity is high.
    """
    url = endpoint.rstrip('/') + "/contentsafety/text:analyze?api-version=2023-10-01"
    headers = {
        "Ocp-Apim-Subscription-Key": key,
        "Content-Type": "application/json"
    }
    payload = {
        "text": text,
        "categories": ["Hate", "SelfHarm", "Sexual", "Violence"],
        "outputType": "FourSeverityLevels"
    }
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=8)
        r.raise_for_status()
        data = r.json() if r.content else {}
        logger.debug("Content Safety response for text '%s': %s", text, data)
        # Try different shapes
        cats = data.get('categoriesAnalysis') or data.get('harmCategories') or []
        # If shape is {category:{...}, severity: N}
        for c in cats:
            # severity may be 0-3 or string
            sev = c.get('severity')
            try:
                sev_num = int(sev)
            except Exception:
                sev_map = {"Safe": 0, "Low": 1, "Medium": 2, "High": 3}
                sev_num = sev_map.get(str(sev), 0)
            # Block Medium or High
            if sev_num >= 2:
                return False, {"contentSafety": c, "used": "content_safety"}
        return True, {"contentSafety": cats, "used": "content_safety"}
    except Exception as e:
        logger.warning("Content Safety fallback failed: %s", e)
        return True, {"fallback_error": str(e), "used": "content_safety"}


def check_bad_words(text: str) -> Tuple[bool, dict]:
    """Use Azure AI Content Safety to screen text (preferred),
    with a fallback to legacy Content Moderator if needed.

    Returns (is_clean, details). When the service is not configured, defaults to clean.
    """
    text = (text or "").strip()
    if not text:
        return True, {}

    key = _get_env('AZURE_CONTENT_SAFETY_KEY')
    endpoint = _get_env('AZURE_CONTENT_SAFETY_ENDPOINT')
    if not key or not endpoint:
        return True, {"skipped": True}

    # 1) Prefer Content Safety for new resources
    cs_clean, cs_details = _moderate_with_content_safety(text, key, endpoint)
    # If Content Safety ran successfully (no fallback_error), trust its result
    if 'fallback_error' not in cs_details:
        return cs_clean, cs_details

    # 2) Fallback to legacy Content Moderator for older resources
    url = endpoint.rstrip('/') + "/contentmoderator/moderate/v1.0/ProcessText/Screen?language=eng&classify=True"
    headers = {
        "Ocp-Apim-Subscription-Key": key,
        "Content-Type": "text/plain"
    }
    try:
        resp = requests.post(url, data=text.encode('utf-8'), headers=headers, timeout=8)
        if resp.status_code >= 400:
            # If legacy endpoint also fails, return Content Safety error outcome (fail-open),
            # but keep 'used' to indicate attempted paths.
            return True, {"error": f"legacy_status_{resp.status_code}", "used": "content_safety->moderator"}
        data = resp.json() if resp.content else {}
        terms = data.get('Terms') or []
        classification = (data.get('Classification') or {})
        if terms:
            return False, {"terms": terms, "used": "content_moderator"}
        for cat in ('Category1', 'Category2', 'Category3'):
            score = (classification.get(cat) or {}).get('Score') or 0
            if score and float(score) >= 0.6:
                return False, {"category": cat, "score": score, "used": "content_moderator"}
        return True, {"classification": classification, "used": "content_moderator"}
    except Exception as e:
        logger.debug("Content Moderator error: %s", e)
        return True, {"error": str(e), "used": "content_safety->skipped"}
