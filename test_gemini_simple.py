# test_gemini_simple.py
import os
import django
import google.generativeai as genai

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

def test_gemini_simple():
    """Test simple et direct de l'API Gemini"""
    try:
        # Configuration
        GEMINI_API_KEY = "AIzaSyDDKX5HmAXyZgNvW4hXbvoFVDzC6TuR0cU"
        genai.configure(api_key=GEMINI_API_KEY)
        
        print("🔧 Test de connexion à Gemini...")
        
        # Test avec un modèle simple
        model = genai.GenerativeModel('models/gemini-2.0-flash')
        response = model.generate_content("Dis-moi simplement 'API Gemini fonctionne !'")
        
        print(f"✅ RÉUSSITE: {response.text}")
        print("🎉 L'API Gemini est opérationnelle !")
        return True
        
    except Exception as e:
        print(f"❌ ÉCHEC: {e}")
        return False

if __name__ == "__main__":
    test_gemini_simple()