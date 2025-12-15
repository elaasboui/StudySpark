# activities/services.py
import logging
import google.generativeai as genai
from django.conf import settings

logger = logging.getLogger(__name__)

# Configuration de l'API Gemini
GEMINI_API_KEY = "AIzaSyDDKX5HmAXyZgNvW4hXbvoFVDzC6TuR0cU"

def configure_gemini():
    """Configure l'API Gemini"""
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        logger.info("✅ API Gemini configurée avec succès")
        return True
    except Exception as e:
        logger.error(f"❌ Erreur configuration Gemini: {e}")
        return False

def generate_activity_content(activity_title, duration=None):
    """
    Génère un contenu pédagogique adapté au type d'activité
    - Quiz si le titre contient "quiz"
    - Exercices pratiques pour les autres cas
    """
    print(f"🚀 DÉBUT GÉNÉRATION - Titre: '{activity_title}'")
    
    if not activity_title or len(activity_title.strip()) < 3:
        print("❌ Titre vide ou trop court")
        return _generate_fallback_content(activity_title, duration)

    # Configuration de Gemini
    if not configure_gemini():
        print("❌ Échec configuration Gemini")
        return _generate_fallback_content(activity_title, duration)

    title = activity_title.strip()
    dur = max(1, duration) if duration and duration > 0 else 1
    
    print(f"📝 Paramètres - Titre: '{title}', Durée: {dur} jours")
    
    # Détection du type d'activité
    is_quiz = "quiz" in title.lower()
    activity_type = "quiz" if is_quiz else "exercices pratiques"
    print(f"🎯 Type d'activité détecté: {activity_type}")
    
    try:
        # Utiliser un modèle flash stable et rapide
        model_name = 'models/gemini-2.0-flash'
        print(f"🤖 Utilisation du modèle: {model_name}")
        
        # Initialisation du modèle
        model = genai.GenerativeModel(model_name)
        
        if is_quiz:
            prompt = f"""
            Crée un QUIZ COMPLET et STRUCTURÉ pour cette activité pédagogique.
            Le quiz doit être prêt à être utilisé immédiatement.
            
            SUJET: {title}
            DURÉE: {dur} jour{'s' if dur > 1 else ''}

            FORMAT ATTENDU (en Markdown) :

            # {title}

            ## 📝 Instructions du Quiz
            **Durée totale** : [Temps estimé pour compléter le quiz]
            **Nombre de questions** : 10-15 questions variées
            **Type d'évaluation** : [Auto-évaluation ou correction par l'enseignant]
            **Barème** : [Système de notation proposé]

            ## 🎯 Objectifs d'Apprentissage
            - [Objectif 1 mesurable]
            - [Objectif 2 mesurable]
            - [Objectif 3 mesurable]

            ## ❓ Questions du Quiz

            ### Partie 1 - Questions à Choix Multiple (5 questions)
            **Question 1:**
            [Énoncé clair de la question]
            A) [Option A]
            B) [Option B]
            C) [Option C]
            D) [Option D]
            **Réponse correcte:** [Lettre de la bonne réponse]
            **Explication:** [Explication détaillée pourquoi cette réponse est correcte]

            **Question 2:**
            [Énoncé clair de la question]
            A) [Option A]
            B) [Option B]
            C) [Option C]
            D) [Option D]
            **Réponse correcte:** [Lettre de la bonne réponse]
            **Explication:** [Explication détaillée pourquoi cette réponse est correcte]

            [Continuer avec 3 autres questions QCM...]

            ### Partie 2 - Vrai ou Faux (3 questions)
            **Question 6:**
            [Affirmation claire]
            **Réponse correcte:** Vrai/Faux
            **Explication:** [Explication détaillée]

            **Question 7:**
            [Affirmation claire]
            **Réponse correcte:** Vrai/Faux
            **Explication:** [Explication détaillée]

            **Question 8:**
            [Affirmation claire]
            **Réponse correcte:** Vrai/Faux
            **Explication:** [Explication détaillée]

            ### Partie 3 - Questions à Réponse Courte (3 questions)
            **Question 9:**
            [Question ouverte nécessitant une réponse courte]
            **Éléments de réponse attendus:**
            - [Point clé 1]
            - [Point clé 2]
            - [Point clé 3]

            **Question 10:**
            [Question ouverte nécessitant une réponse courte]
            **Éléments de réponse attendus:**
            - [Point clé 1]
            - [Point clé 2]
            - [Point clé 3]

            **Question 11:**
            [Question ouverte nécessitant une réponse courte]
            **Éléments de réponse attendus:**
            - [Point clé 1]
            - [Point clé 2]
            - [Point clé 3]

            ### Partie 4 - Cas Pratique (1 question)
            **Question 12:**
            [Scénario réaliste avec mise en situation]
            **Tâche:** [Consigne précise]
            **Critères d'évaluation:**
            - [Critère 1]
            - [Critère 2]
            - [Critère 3]

            ## 📊 Grille d'Évaluation
            | Type Question | Nombre | Points par question | Total |
            |---------------|--------|---------------------|-------|
            | QCM           | 5      | 2 points            | 10    |
            | Vrai/Faux     | 3      | 1 point             | 3     |
            | Réponse courte| 3      | 3 points            | 9     |
            | Cas pratique  | 1      | 8 points            | 8     |
            | **Total**     | **12** |                     | **30**|

            ## 💡 Conseils pour Réussir
            - [Conseil 1 pratique]
            - [Conseil 2 pratique]
            - [Conseil 3 pratique]

            TON: Professionnel, clair, structuré. Chaque question doit tester une compétence spécifique.
            Les explications doivent être pédagogiques et formatrices.
            """
        else:
            prompt = f"""
            Crée UNIQUEMENT des EXERCICES PRATIQUES pour cette activité pédagogique.
            Ne génère PAS d'introduction, de théorie, d'objectifs ou d'autres sections.
            
            SUJET: {title}
            DURÉE: {dur} jour{'s' if dur > 1 else ''}

            FORMAT ATTENDU (en Markdown) :

            # {title}

            ## 🎯 Exercices Pratiques

            ### Exercice 1 - Application Immédiate
            **Objectif** : [Objectif concret et mesurable]
            **Consigne** : [Instructions claires et précises]
            **Durée estimée** : [Temps nécessaire]
            **Matériel nécessaire** : [Liste du matériel si applicable]
            **Étapes à suivre** :
            1. [Première étape concrète]
            2. [Deuxième étape concrète]
            3. [Troisième étape concrète]
            **Critères de réussite** : [Comment évaluer la réussite]

            ### Exercice 2 - Mise en Situation
            **Objectif** : [Objectif concret et mesurable]
            **Consigne** : [Instructions claires et précises]
            **Durée estimée** : [Temps nécessaire]
            **Scénario** : [Description du contexte réaliste]
            **Tâches à accomplir** :
            - [Tâche spécifique 1]
            - [Tâche spécifique 2]
            - [Tâche spécifique 3]
            **Points d'attention** : [Éléments à surveiller]

            ### Exercice 3 - Défi Avancé
            **Objectif** : [Objectif challengeant]
            **Consigne** : [Instructions pour un défi complexe]
            **Durée estimée** : [Temps nécessaire]
            **Complexité** : [Niveau de difficulté]
            **Livrables attendus** :
            - [Production concrète 1]
            - [Production concrète 2]
            **Aide disponible** : [Ressources ou indices si bloqué]

            ### Exercice 4 - Travail en Groupe
            **Objectif** : [Objectif collaboratif]
            **Consigne** : [Instructions pour le travail d'équipe]
            **Durée estimée** : [Temps nécessaire]
            **Rôles** : [Répartition des rôles dans l'équipe]
            **Processus collaboratif** :
            1. [Phase de collaboration 1]
            2. [Phase de collaboration 2]
            3. [Phase de collaboration 3]
            **Évaluation par les pairs** : [Méthode de feedback]

            TON: Direct, pratique, concret, axé sur l'action. Chaque exercice doit être IMMÉDIATEMENT utilisable.
            Chaque consigne doit être CLAIRE et EXÉCUTABLE sans explications supplémentaires.
            """
        
        print(f"📤 Envoi du prompt {activity_type} à Gemini...")
        response = model.generate_content(prompt)
        print("📥 Réponse reçue de Gemini")
        
        if response and response.text:
            generated_content = response.text.strip()
            print(f"✅ {activity_type.upper()} GÉNÉRÉ AVEC SUCCÈS - {len(generated_content)} caractères")
            return generated_content
        else:
            print(f"❌ Réponse vide de l'API pour {activity_type}")
            return _generate_fallback_content(title, dur, is_quiz)
            
    except Exception as e:
        print(f"💥 ERREUR Gemini: {e}")
        return _generate_fallback_content(title, dur, is_quiz)

def translate_activity_content(content: str, target_lang: str) -> str:
    """Traduit le contenu d'une activité vers la langue cible en conservant la structure Markdown.

    target_lang: code ISO court attendu (ex: 'en', 'fr', 'es', 'de', 'ar').
    Retourne le texte traduit ou le contenu d'origine en cas d'erreur.
    """
    if not content or not target_lang:
        return content

    # Configurer l'API
    if not configure_gemini():
        return content

    try:
        model_name = 'models/gemini-2.0-flash'
        model = genai.GenerativeModel(model_name)

        prompt = (
            "Tu es un traducteur professionnel. Traduis le contenu suivant en "
            f"langue cible: {target_lang}. Conserve strictement la structure Markdown, les listes, les titres, "
            "les blocs de code si présents, et n'ajoute aucune explication hors traduction. "
            "Si des parties sont des labels d'interface (boutons, badges), traduis-les aussi." 
        )

        response = model.generate_content([
            {"text": prompt},
            {"text": "\n\n===== CONTENU À TRADUIRE =====\n"},
            {"text": content},
            {"text": "\n===== FIN ====="},
        ])

        if response and getattr(response, 'text', None):
            return response.text.strip()
        return content
    except Exception as e:
        logger.error(f"Erreur lors de la traduction IA: {e}")
        return content

def _generate_fallback_content(title, duration, is_quiz=False):
    """
    Contenu de secours adapté au type d'activité
    """
    print(f"🔄 Utilisation du contenu de secours pour {'quiz' if is_quiz else 'exercices'}")
    duration_text = f"{duration} jour{'s' if duration > 1 else ''}"
    
    if is_quiz:
        return f"""
# {title}

## 📝 Instructions du Quiz
**Durée totale** : 60 minutes
**Nombre de questions** : 12 questions
**Type d'évaluation** : Auto-évaluation avec corrections détaillées
**Barème** : Notation sur 30 points

## 🎯 Objectifs d'Apprentissage
- Vérifier la compréhension des concepts fondamentaux
- Évaluer la capacité d'application des connaissances
- Tester l'analyse et la résolution de problèmes

## ❓ Questions du Quiz

### Partie 1 - Questions à Choix Multiple

**Question 1:**
Quelle est la caractéristique principale du sujet abordé ?
A) Option A
B) Option B  
C) Option C
D) Option D
**Réponse correcte:** C
**Explication:** La option C représente la caractéristique la plus importante car...

**Question 2:**
Quel est l'élément essentiel à considérer ?
A) Facteur A
B) Facteur B
C) Facteur C
D) Facteur D
**Réponse correcte:** B
**Explication:** Le facteur B est déterminant car...

### Partie 2 - Vrai ou Faux

**Question 3:**
Cette affirmation décrit correctement le concept.
**Réponse correcte:** Vrai
**Explication:** L'affirmation est correcte car elle correspond à la définition établie.

**Question 4:**
Cette pratique est recommandée dans tous les cas.
**Réponse correcte:** Faux
**Explication:** Cette pratique n'est pas universellement applicable, elle dépend du contexte.

### Partie 3 - Questions à Réponse Courte

**Question 5:**
Expliquez brièvement le principe fondamental.
**Éléments de réponse attendus:**
- Définition claire du principe
- Exemple d'application
- Importance dans le contexte

**Question 6:**
Quelles sont les trois étapes principales du processus ?
**Éléments de réponse attendus:**
- Identification de l'étape 1
- Description de l'étape 2  
- Finalisation avec l'étape 3

## 📊 Grille d'Évaluation
| Type Question | Nombre | Points par question | Total |
|---------------|--------|---------------------|-------|
| QCM           | 5      | 2 points            | 10    |
| Vrai/Faux     | 3      | 1 point             | 3     |
| Réponse courte| 3      | 3 points            | 9     |
| Cas pratique  | 1      | 8 points            | 8     |
| **Total**     | **12** |                     | **30**|

## 💡 Conseils pour Réussir
- Lisez attentivement chaque question
- Gèrez votre temps efficacement
- Vérifiez vos réponses avant de soumettre
"""
    else:
        return f"""
# {title}

## 🎯 Exercices Pratiques

### Exercice 1 - Application de Base
**Objectif** : Maîtriser les concepts fondamentaux
**Consigne** : Réalisez les tâches suivantes en suivant les étapes indiquées
**Durée estimée** : 45 minutes
**Matériel nécessaire** : Accès aux ressources de base
**Étapes à suivre** :
1. Identifiez les éléments clés du sujet
2. Appliquez la méthode principale sur un cas simple
3. Documentez vos résultats et observations
**Critères de réussite** : Réalisation complète des 3 étapes avec documentation

### Exercice 2 - Cas Concret
**Objectif** : Résoudre un problème réaliste
**Consigne** : Utilisez les compétences acquises pour résoudre ce scénario
**Durée estimée** : 60 minutes
**Scénario** : Situation professionnelle typique nécessitant l'application des connaissances
**Tâches à accomplir** :
- Analysez le contexte fourni
- Proposez une solution adaptée
- Justifiez vos choix méthodologiques
**Points d'attention** : Pertinence de la solution, qualité de la justification

### Exercice 3 - Projet Synthèse
**Objectif** : Intégrer l'ensemble des apprentissages
**Consigne** : Développez une solution complète pour le problème proposé
**Durée estimée** : 90 minutes
**Complexité** : Intermédiaire
**Livrables attendus** :
- Documentation du processus
- Solution opérationnelle
- Présentation des résultats
**Aide disponible** : Conseils méthodologiques sur demande

### Exercice 4 - Collaboration d'Équipe
**Objectif** : Appliquer les concepts en mode collaboratif
**Consigne** : Travaillez en équipe pour résoudre le défi proposé
**Durée estimée** : 75 minutes
**Rôles** : Analyste, Concepteur, Validateur, Documentaliste
**Processus collaboratif** :
1. Répartition des rôles et planification
2. Travail parallèle sur les différentes composantes
3. Intégration et validation collective
**Évaluation par les pairs** : Feedback structuré sur la contribution de chacun
"""