import json
import urllib
import requests  # Pour DeepInfra API
from django.http import Http404, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.conf import settings  # Pour API key
from accounts.models import User
from .models import Exercice, Submission
from django.contrib import messages
import logging

logger = logging.getLogger(__name__)

def truncatewords(text, num_words=15):
    """Helper pour troncature (équivalent filtre Django)"""
    words = text.split()
    if len(words) <= num_words:
        return text
    return ' '.join(words[:num_words]) + '...'

def exercice_list(request):
    exercices = Exercice.objects.all()

    if request.method == "POST":
        title = request.POST.get("title")
        description = request.POST.get("description")
        question = request.POST.get("question")
        answer = request.POST.get("answer")
        type_ = request.POST.get("type")
        difficulty = request.POST.get("difficulty")
        points = request.POST.get("points")
        
        pdf_file = request.FILES.get("pdf_file") if 'pdf_file' in request.FILES else None
        if pdf_file:
            if pdf_file.size > 10 * 1024 * 1024:
                messages.error(request, "Le fichier PDF dépasse 10MB.")
                return redirect('exercices:list')

        try:
            author = request.user
            exercice = Exercice.objects.create(
                title=title,
                description=description,
                question=question,
                answer=answer,
                type=type_,
                author=author,
                difficulty=difficulty,
                points=points,
                pdf_file=pdf_file,
            )

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                difficulty_html = ""
                if exercice.difficulty == 'easy':
                    difficulty_html = '<i class="fa-solid fa-circle" style="color: #10b981; font-size: 8px;"></i> Facile'
                elif exercice.difficulty == 'medium':
                    difficulty_html = '<i class="fa-solid fa-circle" style="color: #f59e0b; font-size: 8px;"></i> Moyen'
                elif exercice.difficulty == 'hard':
                    difficulty_html = '<i class="fa-solid fa-circle" style="color: #ef4444; font-size: 8px;"></i> Difficile'
                else:
                    difficulty_html = exercice.get_difficulty_display()
                
                question_truncated = truncatewords(exercice.question, 15)
                
                pdf_link_html = f'<a href="{exercice.pdf_file.url}" class="btn btn-sm btn-info ms-1" download><i class="fa-solid fa-download"></i> PDF</a>' if exercice.pdf_file else ""
                
                pdf_preview_html = ""
                if exercice.pdf_file:
                    pdf_preview_html = f"""
                    <object data="{exercice.pdf_file.url}" type="application/pdf" width="100%" height="200px" style="border: none; background: white;">
                      <div style="background: #f8f9fa; height: 200px; display: flex; flex-direction: column; align-items: center; justify-content: center;">
                        <i class="fa-solid fa-file-pdf" style="font-size: 64px; color: #dc3545;"></i>
                        <p class="small text-muted mt-2">PDF non supporté—<a href="{exercice.pdf_file.url}" download>Téléchargez ici</a></p>
                      </div>
                    </object>
                    <div class="position-absolute bottom-0 end-0 p-2">
                      <a href="{exercice.pdf_file.url}" class="btn btn-sm btn-primary" download title="Télécharger PDF">
                        <i class="fa-solid fa-download"></i>
                      </a>
                    </div>
                    """
                else:
                    pdf_preview_html = """
                    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); height: 200px; display: flex; align-items: center; justify-content: center;">
                      <i class="fa-light fa-clipboard-question" style="font-size: 64px; color: white;"></i>
                    </div>
                    """

                exercice_html = f"""
                <div class="col-lg-4 col-md-6">
                  <div class="tp-courses__item mb-30">
                    <div class="tp-courses__thumb w-img fix p-relative">
                      {pdf_preview_html}
                      <span class="tp-courses__cat cat-color-1 position-absolute top-10 start-10">
                        <a href="{reverse('exercices:exercice_detail', args=[exercice.id])}">{exercice.get_type_display()}</a>
                      </span>
                    </div>
                    <div class="tp-courses__content white-bg">
                      <div class="tp-courses__meta">
                        <span>{difficulty_html}</span>
                        <span><i class="fa-light fa-star"></i> {exercice.points} pts</span>
                      </div>
                      <h3 class="tp-courses__title"><a href="{reverse('exercices:exercice_detail', args=[exercice.id])}">{exercice.title}</a></h3>
                      <div class="text-center px-3 mb-3">
                        <p class="small text-muted" style="min-height: 60px; line-height: 1.6;">{question_truncated}</p>
                      </div>
                      <div class="tp-courses__price d-flex justify-content-between align-items-center border-top pt-3">
                        <div class="small">
                          <i class="fa-light fa-user"></i> {exercice.author.first_name}
                        </div>
                        <div>
                          <a href="{reverse('exercices:exercice_detail', args=[exercice.id])}" class="tp-btn-2 tp-btn-3">Résoudre</a>
                          {pdf_link_html}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
                """
                return JsonResponse({"success": True, "exercice_html": exercice_html})

            messages.success(request, "Exercice créé avec succès (avec PDF si joint) !")
            return redirect('exercices:list')

        except Exception as e:
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"success": False, "errors": str(e)})
            messages.error(request, f"Erreur lors de la création de l'exercice : {e}")
            return redirect('exercices:list')

    # GET with filters
    search_query = request.GET.get('search', '').strip()
    type_filter = request.GET.get('type', '').strip()
    difficulty_filter = request.GET.get('difficulty', '').strip()
    min_points = request.GET.get('min_points', '').strip()

    if search_query:
        exercices = exercices.filter(title__icontains=search_query) | exercices.filter(question__icontains=search_query)
    if type_filter:
        exercices = exercices.filter(type=type_filter)
    if difficulty_filter:
        exercices = exercices.filter(difficulty=difficulty_filter)
    if min_points:
        try:
            exercices = exercices.filter(points__gte=int(min_points))
        except ValueError:
            pass

    context = {
        'exercices': exercices,
        'search': search_query,
        'type': type_filter,
        'difficulty': difficulty_filter,
        'min_points': min_points,
        'type_choices': Exercice.TYPE_CHOICES,
        'difficulty_choices': Exercice.DIFFICULTY_CHOICES,
    }

    return render(request, 'exercices/exercice.html', context)

def generate_ai_response(request, id):
    """Endpoint : Génère réponse IA via DeepInfra pour l'exercice donné"""
    if not request.user.is_authenticated or request.user.role != 'student':
        return JsonResponse({'error': 'Accès refusé.'}, status=403)

    exercice = get_object_or_404(Exercice, id=id)

    api_key = getattr(settings, 'DEEPINFRA_API_KEY', None)
    if not api_key:
        return JsonResponse({'error': 'Clé API non configurée.'}, status=500)

    url = 'https://api.deepinfra.com/v1/openai/chat/completions'
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
    }

    prompt = f"Génère une réponse concise et pertinente à cette question : {exercice.question}. Réponds en français."

    data = {
        'model': 'meta-llama/Meta-Llama-3-8B-Instruct',
        'messages': [
            {'role': 'system', 'content': 'Tu es un assistant éducatif qui génère des réponses courtes et précises.'},
            {'role': 'user', 'content': prompt},
        ],
        'max_tokens': 200,
        'temperature': 0.7,
    }

    try:
        response = requests.post(url, headers=headers, json=data, timeout=30)
        response.raise_for_status()

        result = response.json()
        generated_text = result['choices'][0]['message']['content'].strip()

        return JsonResponse({'response': generated_text})

    except requests.exceptions.RequestException as e:
        logger.error(f"DeepInfra API error: {e}")
        return JsonResponse({'error': 'Erreur API IA. Réessayez.'}, status=500)

def exercice_detail_html(request, id):
    exercice = get_object_or_404(Exercice, id=id)
    submission = None
    submissions = None

    if request.user.is_authenticated and request.user.role == 'student':
        submission = Submission.objects.filter(exercice=exercice, student=request.user).first()

    if request.user.is_authenticated and request.user.role == 'teacher' and request.user == exercice.author:
        submissions = Submission.objects.filter(exercice=exercice).select_related('student').order_by('-submitted_at')

    if request.method == "POST":
        if request.user.is_authenticated and request.user.role == 'student' and 'submit_answer' in request.POST:
            answer_text = request.POST.get("answer_text")
            if not submission:
                Submission.objects.create(
                    exercice=exercice,
                    student=request.user,
                    answer_text=answer_text
                )
                messages.success(request, "Votre réponse a été soumise avec succès !")
            else:
                submission.answer_text = answer_text
                submission.save()
                messages.info(request, "Votre réponse a été mise à jour.")
            return redirect('exercices:exercice_detail', id=exercice.id)

        elif request.user.is_authenticated and request.user.role == 'teacher' and request.user == exercice.author and 'rate_submission' in request.POST:
            submission_id = request.POST.get("submission_id")
            rating = request.POST.get("rating")
            feedback = request.POST.get("feedback", "")
            try:
                sub = Submission.objects.get(id=submission_id)
                sub.rating = int(rating) if rating else None
                sub.feedback = feedback
                sub.save()
                messages.success(request, f"Note mise à jour pour {sub.student.username}.")
            except (ValueError, Submission.DoesNotExist):
                messages.error(request, "Erreur lors de la notation.")
            return redirect('exercices:exercice_detail', id=exercice.id)

        else:
            # Handle edit
            exercice.title = request.POST.get("title")
            exercice.description = request.POST.get("description")
            exercice.question = request.POST.get("question")
            exercice.answer = request.POST.get("answer")
            exercice.type = request.POST.get("type")
            exercice.difficulty = request.POST.get("difficulty")
            exercice.points = request.POST.get("points")
            
            if 'pdf_file' in request.FILES:
                if exercice.pdf_file:
                    exercice.pdf_file.delete(save=False)
                exercice.pdf_file = request.FILES['pdf_file']

            exercice.save()
            messages.success(request, "✅ Exercice mis à jour avec succès !")
            return redirect('exercices:exercice_detail', id=exercice.id)

    context = {
        'exercice': exercice,
        'submission': submission,
        'submissions': submissions,
        'type_choices': Exercice.TYPE_CHOICES,
        'difficulty_choices': Exercice.DIFFICULTY_CHOICES,
    }

    return render(request, 'exercices/exercice-details.html', context)

def exercice_delete(request, exercice_id):
    exercice = get_object_or_404(Exercice, id=exercice_id)
    
    if request.method == 'POST':
        if exercice.pdf_file:
            exercice.pdf_file.delete(save=False)
        exercice.delete()
        messages.success(request, "Exercice supprimé avec succès !")
        return redirect('exercices:list')
    
    return render(request, 'exercices/exercice_confirm_delete.html', {'exercice': exercice})