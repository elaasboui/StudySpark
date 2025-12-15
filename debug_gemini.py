# debug_gemini.py
import os
import django
import google.generativeai as genai

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

def debug_gemini():
    print("=== DÉBUT DU DEBUG GEMINI ===")
    
    # Test 1: Configuration
    try:
        genai.configure(api_key="AIzaSyDDKX5HmAXyZgNvW4hXbvoFVDzC6TuR0cU")
        print("✅ Configuration API réussie")
    except Exception as e:
        print(f"❌ Erreur configuration: {e}")
        return

    # Test 2: Modèle
    try:
        model = genai.GenerativeModel('models/gemini-2.0-flash')
        print("✅ Modèle initialisé")
    except Exception as e:
        print(f"❌ Erreur modèle: {e}")
        return

    # Test 3: Génération simple
    try:
        response = model.generate_content("Réponds 'TEST OK'")
        print(f"✅ Génération simple: {response.text}")
    except Exception as e:
        print(f"❌ Erreur génération: {e}")
        return

    # Test 4: Génération complète
    try:
        from activities.services import generate_activity_content
        result = generate_activity_content("Test debug", duration=2)
        if result:
            print(f"✅ Génération complète: {len(result)} caractères")
        else:
            print("❌ Génération complète échouée")
    except Exception as e:
        print(f"❌ Erreur service: {e}")

    print("=== FIN DU DEBUG ===")

if __name__ == "__main__":
    debug_gemini()