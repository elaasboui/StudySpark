import os
import requests
from django.conf import settings

# Set Hugging Face cache directory
os.environ["HF_HOME"] = "C:\\hf_cache"

try:
    from transformers import AutoTokenizer, AutoModelForCausalLM
    import torch

    # Initialize model and tokenizer
    model_name = "microsoft/DialoGPT-small"
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name)
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False
    print("AI libraries not available, using fallback text processing")

try:
    from deep_translator import GoogleTranslator
    TRANSLATOR_AVAILABLE = True
except ImportError:
    TRANSLATOR_AVAILABLE = False
    print("deep-translator library not available")

try:
    import openai
    # Read key safely from settings or environment
    _openai_key = getattr(settings, 'OPENAI_API_KEY', os.getenv('OPENAI_API_KEY', ''))
    if _openai_key:
        openai.api_key = _openai_key
        OPENAI_AVAILABLE = True
    else:
        OPENAI_AVAILABLE = False
        print("OpenAI API key not configured, skipping OpenAI integration")
except ImportError:
    OPENAI_AVAILABLE = False
    print("OpenAI library not available")

# Gemini (Google Generative AI)
try:
    import google.generativeai as genai  # type: ignore
    GEMINI_AVAILABLE = True
except Exception:
    genai = None
    GEMINI_AVAILABLE = False
    print("google-generativeai not available")

def rewrite_text(text):
    """
    Rewrite text using DialoGPT model for better course descriptions.
    """
    if not text:
        return text

    if AI_AVAILABLE:
        try:
            # Encode the input text
            input_ids = tokenizer.encode(text + tokenizer.eos_token, return_tensors='pt')

            # Generate rewritten text
            output_ids = model.generate(
                input_ids,
                max_length=200,  # Increased for longer descriptions
                pad_token_id=tokenizer.eos_token_id,
                do_sample=True,
                top_p=0.95,
                temperature=0.7,
                num_return_sequences=1
            )

            # Decode the generated text (excluding the input)
            rewritten = tokenizer.decode(output_ids[:, input_ids.shape[-1]:][0], skip_special_tokens=True)

            # Clean up the rewritten text
            rewritten = rewritten.strip()
            if not rewritten.endswith('.'):
                rewritten += '.'

            return rewritten

        except Exception as e:
            # Fallback to simple rewrite if AI fails
            print(f"AI rewrite failed: {e}")
            rewritten = text[0].upper() + text[1:] if text else text
            if not rewritten.endswith('.'):
                rewritten += '.'
            return rewritten
    else:
        # Fallback when AI is not available
        rewritten = text[0].upper() + text[1:] if text else text
        if not rewritten.endswith('.'):
            rewritten += '.'
        return rewritten

def call_ai_rewrite_api(text):
    """
    Call an external AI API to rewrite text.
    This is a placeholder for integrating with an AI service.
    """
    try:
        # Example API call (replace with actual endpoint)
        response = requests.post(
            'http://127.0.0.1:5000/rewrite',  # Assuming Flask app runs on port 5000
            json={'text': text},
            timeout=10
        )
        if response.status_code == 200:
            return response.json().get('rewritten', text)
        else:
            return text
    except requests.RequestException:
        # Fallback to local AI rewrite if API is unavailable
        return rewrite_text(text)

def rewrite_text_with_openai(text):
    """
    Rewrite text using OpenAI API for better course descriptions.
    """
    if not text or not OPENAI_AVAILABLE:
        return rewrite_text(text)  # Fallback to existing method

    try:
        client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that improves course descriptions. Make them more engaging, professional, and clear while keeping the original meaning."},
                {"role": "user", "content": f"Please improve this course description: {text}"}
            ],
            max_tokens=300,
            temperature=0.7
        )
        improved_text = response.choices[0].message.content.strip()
        return improved_text
    except Exception as e:
        print(f"OpenAI rewrite failed: {e}")
        return rewrite_text(text)  # Fallback


def _get_gemini_model(model_name: str):
    # Accept both 'gemini-1.5-flash' and 'models/gemini-1.5-flash'
    if model_name.startswith('models/'):
        return genai.GenerativeModel(model_name)
    if model_name.startswith('gemini'):
        return genai.GenerativeModel(f'models/{model_name}')
    return genai.GenerativeModel(model_name)


def rewrite_text_with_gemini(text: str) -> str:
    """Improve a course description using Gemini with a professional, creative tone.

    - Keeps original meaning
    - Enhances clarity and structure
    - Uses engaging, student-friendly language
    - Returns 4-6 sentences by default
    """
    text = (text or '').strip()
    if not text:
        return text

    api_key = getattr(settings, 'GEMINI_API_KEY', '') or os.getenv('GEMINI_API_KEY', '')
    model_name = getattr(settings, 'GEMINI_MODEL', 'gemini-1.5-flash')

    if not GEMINI_AVAILABLE or not api_key:
        # Fallback to any other available method
        return rewrite_text(text)

    try:
        genai.configure(api_key=api_key)
        model = _get_gemini_model(model_name)

        system = (
            "You are an expert course copywriter. Improve the text to be more professional, clear, and engaging. "
            "Keep the original meaning, add a touch of creativity, and avoid exaggeration."
        )
        prompt = (
            "Rewrite the following course description in 4-6 sentences. "
            "Use concise paragraphs, positive and inclusive tone, and highlight learning outcomes.\n\n"
            f"Original description:\n{text}"
        )

        resp = model.generate_content([system, prompt])
        improved = (getattr(resp, 'text', '') or '').strip()
        return improved or rewrite_text(text)
    except Exception as e:
        print(f"Gemini rewrite failed: {e}")
        # Try a simple fallback to a default model
        try:
            model = genai.GenerativeModel('models/gemini-1.5-flash')
            resp = model.generate_content(["You are a helpful assistant.", f"Improve this course description: {text}"])
            return (getattr(resp, 'text', '') or '').strip() or rewrite_text(text)
        except Exception:
            return rewrite_text(text)

def translate_text(description, target_lang='en'):
    """
    Translate text using deep_translator library.
    """
    if not description or not TRANSLATOR_AVAILABLE:
        return description

    try:
        # Detect the source language automatically or assume French if not specified
        # Since the course descriptions are likely in French, we'll translate from French to target_lang
        translated = GoogleTranslator(source='fr', target=target_lang).translate(description)
        return translated
    except Exception as e:
        print(f"Translation failed: {e}")
        return description  # Return original text if translation fails
