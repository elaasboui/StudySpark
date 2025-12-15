from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse, HttpResponseForbidden, HttpResponse
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.core.mail import send_mail

import logging
import math
import urllib.request
import urllib.error
import json
import re
import os

from .models import Activity, GeneratedContent, ActivityEnrollment, QuizResult, WorkMaterial, BadgeAward, ActivityFeedback
from .forms import ActivityForm, ActivitySearchForm, EnrollmentForm, WorkSubmissionForm, WorkCorrectionForm, ActivityFeedbackForm
from .services import generate_activity_content, translate_activity_content

logger = logging.getLogger(__name__)

# ====================== DÉCORATEURS ======================
def teacher_required(view_func):
    """Décorateur pour vérifier si l'utilisateur est un teacher"""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('signin')
        if not hasattr(request.user, 'is_teacher') or not request.user.is_teacher():
            messages.error(request, "Accès refusé. Seuls les enseignants peuvent effectuer cette action.")
            return redirect('activities:list')
        return view_func(request, *args, **kwargs)
    return wrapper

def student_required(view_func):
    """Décorateur pour vérifier si l'utilisateur est un student"""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('signin')
        if not hasattr(request.user, 'is_student') or not request.user.is_student():
            messages.error(request, "Accès refusé. Seuls les étudiants peuvent effectuer cette action.")
            return redirect('activities:list')
        return view_func(request, *args, **kwargs)
    return wrapper

# ====================== FONCTIONS UTILITAIRES ======================
def hide_quiz_answers(content):
    """Filtre le contenu du quiz pour supprimer les réponses correctes, explications et critères."""
    lines = content.split('\n')
    filtered_lines = []
    skip = False

    keywords_to_skip = [
        '**Réponse correcte:**',
        '**Explication:**',
        '**Éléments de réponse attendus:**',
        '**Critères d\'évaluation:**'
    ]

    for line in lines:
        stripped_line = line.strip()
        
        if any(stripped_line.startswith(keyword) for keyword in keywords_to_skip):
            skip = True
            continue
        
        if skip:
            if stripped_line.startswith('**Question') or stripped_line.startswith('###') or stripped_line.startswith('##') or not stripped_line:
                skip = False
            else:
                continue
        
        filtered_lines.append(line)

    return '\n'.join(filtered_lines)


def parse_quiz_questions(content):
    """Parse le contenu du quiz pour extraire les questions et réponses"""
    questions = []
    lines = content.split('\n')
    current_question = None
    question_counter = 0
    
    for line in lines:
        stripped_line = line.strip()
        
        # Détection d'une nouvelle question
        if stripped_line.startswith('**Question') or (stripped_line.startswith('Question') and '?' in stripped_line):
            if current_question:
                questions.append(current_question)
            question_counter += 1
            current_question = {
                'number': question_counter,
                'text': '',
                'options': [],
                'type': 'qcm',
                'correct_answer': '',
                'explanation': ''
            }
            question_text = re.sub(r'\*\*Question \d+:\*\*', '', stripped_line).strip()
            question_text = re.sub(r'Question \d+:', '', question_text).strip()
            if question_text:
                current_question['text'] = question_text
        
        # Détection des options QCM
        elif stripped_line.startswith(('A)', 'B)', 'C)', 'D)')):
            option_text = stripped_line[2:].strip()
            option_letter = stripped_line[0]
            current_question['options'].append({
                'letter': option_letter,
                'text': option_text
            })
        
        # Détection des questions Vrai/Faux
        elif 'Vrai' in stripped_line or 'Faux' in stripped_line:
            if current_question and not current_question['options']:
                current_question['options'] = [
                    {'letter': 'V', 'text': 'Vrai'},
                    {'letter': 'F', 'text': 'Faux'}
                ]
        
        # Détection des réponses correctes
        elif stripped_line.startswith('**Réponse correcte:**'):
            correct_answer = stripped_line.replace('**Réponse correcte:**', '').strip()
            current_question['correct_answer'] = correct_answer
        
        # Détection des explications
        elif stripped_line.startswith('**Explication:**'):
            explanation = stripped_line.replace('**Explication:**', '').strip()
            current_question['explanation'] = explanation
        
        # Ajouter du texte à la question
        elif current_question and stripped_line and not stripped_line.startswith('###') and not stripped_line.startswith('##'):
            if not current_question['text']:
                current_question['text'] = stripped_line
            elif not current_question['options'] and not stripped_line.startswith(('A)', 'B)', 'C)', 'D)')):
                current_question['text'] += ' ' + stripped_line
    
    if current_question:
        questions.append(current_question)
    
    return questions


def generate_quiz_form(questions):
    """Génère le contenu HTML des questions du quiz (sans balises <form>)"""
    form_html = ''
    
    for i, question in enumerate(questions):
        form_html += f'<div class="quiz-question mb-4 p-3 border rounded">\n'
        form_html += f'<h5 class="question-title">Question {question["number"]}</h5>\n'
        form_html += f'<p class="question-text fw-bold">{question["text"]}</p>\n'
        
        if question['options']:
            form_html += '<div class="options ms-3">\n'
            for option in question['options']:
                form_html += f'<div class="form-check mb-2">\n'
                form_html += f'<input class="form-check-input" type="radio" name="question_{i}" id="q{i}_{option["letter"]}" value="{option["letter"]}" required>\n'
                form_html += f'<label class="form-check-label" for="q{i}_{option["letter"]}">\n'
                form_html += f'<strong>{option["letter"]})</strong> {option["text"]}\n'
                form_html += '</label>\n'
                form_html += '</div>\n'
            form_html += '</div>\n'
        else:
            form_html += f'<textarea class="form-control" name="question_{i}" rows="3" placeholder="Votre réponse..." required></textarea>\n'
        
        form_html += '</div>\n'
    
    total_questions = len(questions)
    form_html += '<div class="d-flex justify-content-between align-items-center mt-4">\n'
    form_html += f'<small class="text-muted" id="progress-text">Progression: 0/{total_questions} questions</small>\n'
    form_html += '</div>\n'
    
    return form_html


# ====================== VUES PRINCIPALES ======================

# --- DÉTAIL D'UNE ACTIVITÉ ---
def activity_detail(request, pk):
    try:
        Activity.sync_statuses()
    except Exception:
        pass
    if request.user.is_authenticated and hasattr(request.user, 'is_teacher') and request.user.is_teacher():
        activity = get_object_or_404(Activity, pk=pk)
    else:
        activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    # Activités similaires
    related_activities = Activity.objects.filter(is_active=True).exclude(pk=pk).order_by('?')[:4]

    # Contenu généré par IA
    generated_content = None
    try:
        generated_content = activity.generated_content
    except GeneratedContent.DoesNotExist:
        pass

    # Informations sur l'utilisateur connecté
    user_is_enrolled = False
    user_enrollment = None
    quiz_results = None
    work_submission_form = None
    work_materials = None
    
    if request.user.is_authenticated:
        user_enrollments = ActivityEnrollment.objects.filter(activity=activity, user=request.user, is_active=True)
        user_is_enrolled = user_enrollments.exists()
        
        if user_is_enrolled:
            user_enrollment = user_enrollments.first()
            quiz_results = QuizResult.objects.filter(enrollment=user_enrollment).order_by('-submitted_at')
            
            # Formulaire de soumission de travail pour toutes les activités non-quiz
            if not activity.is_quiz and user_enrollment.can_submit_work:
                work_submission_form = WorkSubmissionForm(instance=user_enrollment)
            
            # Récupérer les matériels de travail (si disponibles)
            work_materials = WorkMaterial.objects.filter(activity=activity, is_active=True)

    # Participants
    participants = ActivityEnrollment.objects.filter(activity=activity, is_active=True).select_related('user')

    # Permissions
    user_can_edit = request.user.is_authenticated and hasattr(request.user, 'is_teacher') and request.user.is_teacher() and activity.created_by == request.user
    user_is_teacher = request.user.is_authenticated and hasattr(request.user, 'is_teacher') and request.user.is_teacher()
    user_is_student = request.user.is_authenticated and hasattr(request.user, 'is_student') and request.user.is_student()

    # Gestion du quiz
    is_quiz = activity.is_quiz
    display_content = activity.content
    quiz_form = None
    quiz_questions = []
    
    if user_is_student and is_quiz:
        display_content = hide_quiz_answers(activity.content)
        quiz_questions = parse_quiz_questions(activity.content)
        quiz_form = generate_quiz_form(quiz_questions)
    
    # Nettoyer l'affichage du contenu généré (retirer # et *)
    if display_content:
        try:
            display_content = re.sub(r'[#*]', '', display_content)
        except Exception:
            pass
    
    # --- SOUMISSION DU QUIZ ---
    if request.method == 'POST' and is_quiz and user_is_student and user_is_enrolled:
        user_answers = {}
        score = 0
        total_questions = len(quiz_questions)
        
        for i, question in enumerate(quiz_questions):
            answer_key = f'question_{i}'
            user_answer = request.POST.get(answer_key, '').strip()
            user_answers[i] = user_answer
            correct_answer = question.get('correct_answer', '')
            if user_answer and user_answer.upper() == correct_answer.upper():
                score += 1
        
        percentage = (score / total_questions) * 100 if total_questions > 0 else 0
        
        quiz_result = QuizResult.objects.create(
            enrollment=user_enrollment,
            score=score,
            max_score=total_questions,
            user_answers=user_answers,
            correct_answers={i: q.get('correct_answer', '') for i, q in enumerate(quiz_questions)},
            question_details=quiz_questions
        )
        
        user_enrollment.quiz_score = percentage
        user_enrollment.quiz_submitted_at = timezone.now()
        try:
            user_enrollment.status = ActivityEnrollment.Status.COMPLETED
        except Exception:
            pass
        user_enrollment.save()
        # Attribuer un badge si le score quiz est entre 50% et 100%
        try:
            if percentage is not None and float(percentage) >= 50.0:
                BadgeAward.objects.get_or_create(
                    user=request.user,
                    activity=activity,
                    type='excellence'
                )
        except Exception:
            pass
        
        messages.success(request, f'Quiz soumis ! Votre score: {score}/{total_questions} ({percentage:.1f}%) - {quiz_result.passed_display}')
        return redirect('activities:detail', pk=activity.pk)
    
    # --- SOUMISSION DE TRAVAIL (dans détail) ---
    elif request.method == 'POST' and user_is_student and user_is_enrolled and not activity.is_quiz:
        # Vérifier la fenêtre de soumission
        if not user_enrollment.can_submit_work:
            if user_enrollment.work_submitted:
                messages.warning(request, "Vous avez déjà soumis votre travail.")
            else:
                messages.error(request, "La période de soumission est terminée.")
            return redirect('activities:detail', pk=activity.pk)

        work_submission_form = WorkSubmissionForm(request.POST, request.FILES, instance=user_enrollment)
        if work_submission_form.is_valid():
            # Re-vérifier juste avant l'enregistrement
            if not user_enrollment.can_submit_work:
                messages.error(request, "La période de soumission est terminée.")
                return redirect('activities:detail', pk=activity.pk)
            enrollment = work_submission_form.save(commit=False)
            enrollment.work_submitted = True
            enrollment.work_submitted_at = timezone.now()
            try:
                enrollment.status = ActivityEnrollment.Status.COMPLETED
            except Exception:
                pass
            enrollment.save()
            messages.success(request, "Votre travail a été soumis avec succès !")
            return redirect('activities:detail', pk=activity.pk)
        else:
            messages.error(request, "Veuillez corriger les erreurs dans votre soumission.")
    
    # Préparer la correction détaillée du dernier quiz soumis (si présent)
    last_quiz_corrections = []
    last_quiz_result = None
    if user_is_student and is_quiz and quiz_results and hasattr(quiz_results, 'exists') and quiz_results.exists():
        last_quiz_result = quiz_results.first()
        try:
            q_list = list(last_quiz_result.question_details or [])
            ua = last_quiz_result.user_answers or {}
            # JSONField peut sérialiser les clés en str, on gère int et str
            for idx, q in enumerate(q_list):
                key_str = str(idx)
                user_ans = ua.get(idx, ua.get(key_str))
                correct_ans = q.get('correct_answer', '')
                is_correct = False
                if user_ans:
                    is_correct = str(user_ans).strip().upper() == str(correct_ans).strip().upper()
                last_quiz_corrections.append({
                    'index': idx + 1,
                    'text': q.get('text', ''),
                    'user_answer': user_ans,
                    'correct_answer': correct_ans,
                    'is_correct': is_correct,
                })
        except Exception:
            last_quiz_corrections = []

    context = {
        'activity': activity,
        'related_activities': related_activities,
        'generated_content': generated_content,
        'user_can_edit': user_can_edit,
        'user_is_teacher': user_is_teacher,
        'user_is_student': user_is_student,
        'user_is_enrolled': user_is_enrolled,
        'user_enrollment': user_enrollment,
        'participants': participants,
        'participant_count': activity.participant_count,
        'is_quiz': is_quiz,
        'display_content': display_content,
        'quiz_form': quiz_form,
        'quiz_questions': quiz_questions,
        'quiz_results': quiz_results,
        'last_quiz_result': last_quiz_result,
        'last_quiz_corrections': last_quiz_corrections,
        'work_submission_form': work_submission_form,
        'work_materials': work_materials,
        # Feedback
        'feedbacks': ActivityFeedback.objects.filter(activity=activity).select_related('user'),
        'user_feedback': ActivityFeedback.objects.filter(activity=activity, user=request.user).first() if request.user.is_authenticated else None,
        'feedback_form': ActivityFeedbackForm(instance=ActivityFeedback.objects.filter(activity=activity, user=request.user).first()) if request.user.is_authenticated and user_is_student else None,
    }
    return render(request, 'activities/activity_detail.html', context)


# --- SOUMETTRE UN AVIS SUR L'ACTIVITÉ ---
@login_required
@student_required
def submit_feedback(request, pk):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    # L'étudiant doit être inscrit
    is_enrolled = ActivityEnrollment.objects.filter(activity=activity, user=request.user, is_active=True).exists()
    if not is_enrolled:
        messages.error(request, "Vous devez être inscrit à cette activité pour donner un avis.")
        return redirect('activities:detail', pk=activity.pk)

    instance = ActivityFeedback.objects.filter(activity=activity, user=request.user).first()
    if request.method == 'POST':
        form = ActivityFeedbackForm(request.POST, instance=instance)
        if form.is_valid():
            feedback = form.save(commit=False)
            feedback.activity = activity
            feedback.user = request.user
            feedback.save()
            messages.success(request, "Merci pour votre avis !")
        else:
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire d'avis.")
    return redirect('activities:detail', pk=activity.pk)


# --- TRADUCTION IA DU CONTENU D'ACTIVITÉ ---
@login_required
def translate_activity(request, pk):
    """Traduit le contenu d'une activité vers une langue cible, retourne JSON."""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Méthode non autorisée'}, status=405)

    activity = get_object_or_404(Activity, pk=pk, is_active=True)

    try:
        if request.headers.get('Content-Type', '').startswith('application/json'):
            data = json.loads(request.body or '{}')
        else:
            data = request.POST
        target_lang = (data.get('target_lang') or '').strip().lower()
        if not target_lang:
            return JsonResponse({'success': False, 'error': 'Langue cible manquante'}, status=400)

        original = activity.content or ''
        if not original:
            return JsonResponse({'success': False, 'error': "Contenu d'activité vide"}, status=400)

        translated = translate_activity_content(original, target_lang)
        try:
            translated_clean = re.sub(r'[#*]', '', translated or '')
        except Exception:
            translated_clean = translated
        return JsonResponse({'success': True, 'translated': translated_clean, 'lang': target_lang})
    except Exception as e:
        logger.error(f"Erreur traduction activité {pk}: {e}")
        return JsonResponse({'success': False, 'error': 'Erreur interne lors de la traduction'}, status=500)


# --- TÉLÉCHARGEMENT DU MATÉRIEL DE TRAVAIL ---
@login_required
@student_required
def download_work_material(request, pk, material_id):
    """Vue pour télécharger le matériel de travail"""
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    # Vérifier l'inscription
    try:
        enrollment = ActivityEnrollment.objects.get(
            activity=activity,
            user=request.user,
            is_active=True
        )
    except ActivityEnrollment.DoesNotExist:
        messages.error(request, "Vous devez être inscrit à cette activité pour télécharger le matériel.")
        return redirect('activities:detail', pk=activity.pk)

    # Vérifier si c'est un quiz
    if activity.is_quiz:
        messages.error(request, "Les quiz ne disposent pas de matériel de travail.")
        return redirect('activities:detail', pk=activity.pk)

    # Vérifier si l'étudiant peut télécharger
    if not enrollment.can_download_work_materials:
        messages.error(request, "Vous n'avez pas accès au matériel de travail de cette activité.")
        return redirect('activities:detail', pk=activity.pk)

    # Récupérer le matériel
    try:
        material = WorkMaterial.objects.get(
            id=material_id,
            activity=activity,
            is_active=True
        )
    except WorkMaterial.DoesNotExist:
        messages.error(request, "Matériel de travail non trouvé.")
        return redirect('activities:detail', pk=activity.pk)

    # Servir le fichier
    if material.file:
        response = HttpResponse(material.file, content_type='application/octet-stream')
        response['Content-Disposition'] = f'attachment; filename="{os.path.basename(material.file.name)}"'
        return response
    else:
        messages.error(request, "Fichier non disponible.")
        return redirect('activities:detail', pk=activity.pk)


# --- SOUMISSION DE TRAVAIL (PAGE DÉDIÉE) ---
@login_required
@student_required
def submit_work(request, pk):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    # Vérifier l'inscription
    try:
        enrollment = ActivityEnrollment.objects.get(
            activity=activity,
            user=request.user,
            is_active=True
        )
    except ActivityEnrollment.DoesNotExist:
        messages.error(request, "Vous devez être inscrit à cette activité pour soumettre un travail.")
        return redirect('activities:detail', pk=activity.pk)

    # Vérifier si c'est un quiz
    if activity.is_quiz:
        messages.error(request, "Les quiz ne nécessitent pas de soumission de travail.")
        return redirect('activities:detail', pk=activity.pk)

    # Les activités non-quiz acceptent la soumission pendant la fenêtre (géré par can_submit_work)

    # Vérifier si soumission possible
    if not enrollment.can_submit_work:
        if enrollment.work_submitted:
            messages.warning(request, "Vous avez déjà soumis votre travail.")
        else:
            messages.error(request, "La période de soumission est terminée.")
        return redirect('activities:detail', pk=activity.pk)

    if request.method == 'POST':
        form = WorkSubmissionForm(request.POST, request.FILES, instance=enrollment)
        if form.is_valid():
            enrollment = form.save(commit=False)
            enrollment.work_submitted = True
            enrollment.work_submitted_at = timezone.now()
            enrollment.save()
            messages.success(request, "Votre travail a été soumis avec succès !")
            return redirect('activities:detail', pk=activity.pk)
        else:
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire.")
    else:
        form = WorkSubmissionForm(instance=enrollment)

    # Calcul du délai restant (après fin + 24h)
    remaining_time = None
    if activity.is_past and enrollment.can_submit_work:
        deadline = activity.end_date + timezone.timedelta(hours=24)
        delta = deadline - timezone.now()
        if delta.total_seconds() > 0:
            hours = int(delta.total_seconds() // 3600)
            minutes = int((delta.total_seconds() % 3600) // 60)
            remaining_time = f"{hours}h {minutes}min"

    # Récupérer les matériels de travail
    work_materials = WorkMaterial.objects.filter(activity=activity, is_active=True)

    context = {
        'activity': activity,
        'enrollment': enrollment,
        'form': form,
        'remaining_time': remaining_time,
        'work_materials': work_materials,
    }
    return render(request, 'activities/submit_work.html', context)


# --- CORRECTION DE TRAVAIL (PAGE DÉDIÉE) ---
@login_required
@teacher_required
def correct_work(request, pk, enrollment_id):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    if activity.created_by != request.user:
        messages.error(request, "Vous n'avez pas la permission de corriger les travaux de cette activité.")
        return redirect('activities:detail', pk=activity.pk)
    
    try:
        enrollment = ActivityEnrollment.objects.get(id=enrollment_id, activity=activity, work_submitted=True)
    except ActivityEnrollment.DoesNotExist:
        messages.error(request, "Soumission de travail non trouvée.")
        return redirect('activities:detail', pk=activity.pk)
    
    if request.method == 'POST':
        form = WorkCorrectionForm(request.POST, instance=enrollment)
        if form.is_valid():
            corrected_enrollment = form.save(commit=False)
            corrected_enrollment.work_feedback_at = timezone.now()
            # Marquer l'inscription comme terminée après correction
            corrected_enrollment.status = ActivityEnrollment.Status.COMPLETED
            corrected_enrollment.save()
            # Envoi du certificat par email si la note est entre 15 et 20
            try:
                score = corrected_enrollment.work_score
                if score is not None and float(score) >= 15.0 and float(score) <= 20.0:
                    recipient = (corrected_enrollment.user.email or '').strip()
                    if recipient:
                        sender = getattr(settings, 'DEFAULT_FROM_EMAIL', None) or 'no-reply@localhost'
                        subject = f"Certificat - {activity.title}"
                        student_name = corrected_enrollment.user.get_full_name() or corrected_enrollment.user.username
                        message = (
                            f"Félicitations {student_name},\n\n"
                            f"Vous avez obtenu la note de {score}/20 pour l'activité '{activity.title}'.\n"
                            f"Un certificat de réussite vous est attribué.\n\n"
                            f"Cordialement,\nL'équipe pédagogique"
                        )
                        send_mail(subject, message, sender, [recipient], fail_silently=True)
                        BadgeAward.objects.get_or_create(
                            user=corrected_enrollment.user,
                            activity=activity,
                            type='excellence'
                        )
            except Exception:
                pass
            messages.success(request, f"Travail de {corrected_enrollment.user.get_full_name()} corrigé avec succès !")
            return redirect('activities:detail', pk=activity.pk)
        else:
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire.")
    else:
        form = WorkCorrectionForm(instance=enrollment)
    
    return render(request, 'activities/correct_work.html', {
        'activity': activity,
        'enrollment': enrollment,
        'form': form,
    })


# --- CORRECTION IA (PAGE ACTION) ---
@login_required
@teacher_required
def ai_correct_work(request, pk, enrollment_id):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)

    # Autorisation: seul le créateur peut corriger
    if activity.created_by != request.user:
        messages.error(request, "Vous n'avez pas la permission de corriger les travaux de cette activité.")
        return redirect('activities:detail', pk=activity.pk)

    try:
        enrollment = ActivityEnrollment.objects.get(id=enrollment_id, activity=activity, work_submitted=True)
    except ActivityEnrollment.DoesNotExist:
        messages.error(request, "Soumission de travail non trouvée.")
        return redirect('activities:detail', pk=activity.pk)

    # Préparer le contenu pour l'IA
    submission_text = (enrollment.work_submission or '').strip()

    # Si aucun texte, tenter un fallback minimal
    ai_feedback = None
    ai_score = None

    api_key = getattr(settings, 'DEEPSEEK_API_KEY', None)
    if api_key and submission_text:
        try:
            prompt = (
                "Évalue ce travail d'étudiant en 3 points concis:\n"
                "1) Points forts\n2) Points à améliorer\n3) Recommandations\n\n"
                "Retourne le résultat au format JSON strict: {\"score\": <nombre sur 20>, \"feedback\": \"texte\"}.\n\n"
                f"Travail:\n{submission_text}\n"
            )
            payload = {
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": "Tu es un correcteur pédagogique français, concis et juste."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.3,
            }
            req = urllib.request.Request(
                url="https://api.deepseek.com/chat/completions",
                data=json.dumps(payload).encode('utf-8'),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                content = data.get('choices', [{}])[0].get('message', {}).get('content', '')
                # Essayer de parser du JSON depuis la réponse
                try:
                    parsed = json.loads(content)
                    ai_score = parsed.get('score')
                    ai_feedback = parsed.get('feedback')
                except Exception:
                    # Fallback: extraire score approximatif
                    m = re.search(r"(\d{1,2})(?:\s*/\s*20)?", content)
                    if m:
                        ai_score = float(m.group(1))
                        ai_score = max(0.0, min(20.0, ai_score))
                    ai_feedback = content.strip()[:2000]
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError, KeyError) as e:
            logger.warning("AI correction failed: %s", e)

    # Fallback si pas de réponse IA exploitable
    if ai_score is None:
        # Heuristique simple basée sur longueur et présence de structure
        length = len(submission_text)
        coverage = min(1.0, length / 1200.0)
        ai_score = round(10 + 10 * coverage, 1) if submission_text else 8.0
    if not ai_feedback:
        ai_feedback = (
            "Correction automatique: Le travail présente des éléments pertinents. "
            "Développez davantage les arguments clés, structurez les sections et ajoutez des exemples."
        )

    # Enregistrer
    enrollment.work_score = ai_score
    enrollment.work_feedback = ai_feedback
    enrollment.work_feedback_at = timezone.now()
    enrollment.status = ActivityEnrollment.Status.COMPLETED
    enrollment.save()

    # Envoi du certificat par email si la note est entre 15 et 20
    try:
        score = enrollment.work_score
        if score is not None and float(score) >= 15.0 and float(score) <= 20.0:
            recipient = (enrollment.user.email or '').strip()
            if recipient:
                sender = getattr(settings, 'DEFAULT_FROM_EMAIL', None) or 'no-reply@localhost'
                subject = f"Certificat - {activity.title}"
                student_name = enrollment.user.get_full_name() or enrollment.user.username
                message = (
                    f"Félicitations {student_name},\n\n"
                    f"Vous avez obtenu la note de {score}/20 pour l'activité '{activity.title}'.\n"
                    f"Un certificat de réussite vous est attribué.\n\n"
                    f"Cordialement,\nL'équipe pédagogique"
                )
                send_mail(subject, message, sender, [recipient], fail_silently=True)
                BadgeAward.objects.get_or_create(
                    user=enrollment.user,
                    activity=activity,
                    type='excellence'
                )
    except Exception:
        pass

    messages.success(request, f"Correction IA appliquée (note: {ai_score}/20).")
    return redirect('activities:detail', pk=activity.pk)


# --- DÉTECTION IA (PAGE ACTION) ---
@login_required
@teacher_required
def ai_detect_work(request, pk, enrollment_id):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)

    # Autorisation: seul le créateur peut détecter
    if activity.created_by != request.user:
        messages.error(request, "Vous n'avez pas la permission d'analyser les travaux de cette activité.")
        return redirect('activities:detail', pk=activity.pk)

    try:
        enrollment = ActivityEnrollment.objects.get(id=enrollment_id, activity=activity, work_submitted=True)
    except ActivityEnrollment.DoesNotExist:
        messages.error(request, "Soumission de travail non trouvée.")
        return redirect('activities:detail', pk=activity.pk)

    # Les quiz n'ont pas de détection
    if activity.is_quiz:
        messages.error(request, "La détection IA ne s'applique pas aux quiz.")
        return redirect('activities:detail', pk=activity.pk)

    submission_text = (enrollment.work_submission or '').strip()
    if not submission_text:
        messages.error(request, "Aucun texte à analyser pour cette soumission.")
        return redirect('activities:detail', pk=activity.pk)

    api_key = getattr(settings, 'DEEPSEEK_API_KEY', None)
    det_score = None
    det_label = None
    det_expl = None

    if api_key:
        try:
            prompt = (
                "Analyse si le texte fourni semble généré par une IA. "
                "Retourne un JSON strict sous la forme {\"probability\": <0-100>, \"label\": \"humain|ia|mixte\", \"explanation\": \"texte court\"}.\n\n"
                "Critères: perplexité faible, régularité des phrases, tournures typiques IA. Reste concis.\n\n"
                f"Texte:\n{submission_text}\n"
            )
            payload = {
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": "Tu es un détecteur fiable, prudent et concis."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            }
            req = urllib.request.Request(
                url="https://api.deepseek.com/chat/completions",
                data=json.dumps(payload).encode('utf-8'),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                content = data.get('choices', [{}])[0].get('message', {}).get('content', '')
                try:
                    parsed = json.loads(content)
                    det_score = float(parsed.get('probability')) if parsed.get('probability') is not None else None
                    det_label = (parsed.get('label') or '').strip().lower() or None
                    det_expl = (parsed.get('explanation') or '').strip() or None
                except Exception:
                    # Fallback parsage grossier si pas JSON strict
                    m = re.search(r"(\d{1,3})\s*%", content)
                    if m:
                        det_score = max(0.0, min(100.0, float(m.group(1))))
                    if 'humain' in content.lower():
                        det_label = 'humain'
                    elif 'mixte' in content.lower():
                        det_label = 'mixte'
                    elif 'ia' in content.lower():
                        det_label = 'ia'
                    det_expl = content.strip()[:2000]
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError, KeyError) as e:
            logger.warning("AI detection failed: %s", e)

    # Heuristique locale si pas de score
    if det_score is None:
        text = submission_text
        flags = 0
        lower = text.lower()
        if 'en tant qu\'ia' in lower or 'as an ai' in lower or 'language model' in lower:
            flags += 3
        sentences = re.split(r"[\.!?]\s+", text)
        avg_len = sum(len(s.split()) for s in sentences if s) / max(1, len([s for s in sentences if s]))
        if avg_len > 25:
            flags += 1
        unique_ratio = len(set(text.split())) / max(1, len(text.split()))
        if unique_ratio < 0.35:
            flags += 1
        det_score = min(100.0, max(0.0, 20.0 + flags * 15.0))
        det_label = det_label or ('ia' if det_score >= 60 else ('mixte' if det_score >= 40 else 'humain'))
        det_expl = det_expl or "Estimation heuristique locale (sans API) basée sur longueur de phrases et variété lexicale."

    # Enregistrer sur l'enrollment
    enrollment.ai_detection_score = round(float(det_score), 1)
    enrollment.ai_detection_label = det_label
    enrollment.ai_detection_explanation = det_expl
    enrollment.ai_detection_at = timezone.now()
    enrollment.save(update_fields=[
        'ai_detection_score', 'ai_detection_label', 'ai_detection_explanation', 'ai_detection_at'
    ])

    messages.info(request, f"Détection IA: {enrollment.ai_detection_label} ({enrollment.ai_detection_score}%).")
    return redirect('activities:detail', pk=activity.pk)
# --- LISTE DES ACTIVITÉS ---
def activity_list(request):
    try:
        Activity.sync_statuses()
    except Exception:
        pass
    activities = Activity.objects.filter(is_active=True).order_by('-start_date')
    
    status = request.GET.get('status', 'all')
    if status == 'ongoing':
        activities = activities.filter(status=Activity.Status.ONGOING)
    elif status == 'upcoming':
        activities = activities.filter(status=Activity.Status.UPCOMING)
    elif status == 'past':
        activities = activities.filter(status=Activity.Status.PAST)
    
    paginator = Paginator(activities, 9)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    user_enrollments = {}
    if request.user.is_authenticated:
        user_enrollments = {e.activity_id: e for e in ActivityEnrollment.objects.filter(user=request.user, is_active=True)}
    # Flags de rôle pour le template
    user_is_teacher = request.user.is_authenticated and hasattr(request.user, 'is_teacher') and request.user.is_teacher()
    user_is_student = request.user.is_authenticated and hasattr(request.user, 'is_student') and request.user.is_student()

    # Annoter chaque activité avec un indicateur d'inscription utilisateur
    try:
        for activity in page_obj:
            activity.user_is_enrolled = activity.id in user_enrollments
            if activity.user_is_enrolled:
                enr = user_enrollments.get(activity.id)
                try:
                    activity.user_is_completed = (enr and getattr(enr, 'status', None) == ActivityEnrollment.Status.COMPLETED)
                except Exception:
                    activity.user_is_completed = False
            else:
                activity.user_is_completed = False
    except Exception:
        pass

    context = {
        'page_obj': page_obj,
        'user_enrollments': user_enrollments,
        'current_status': status,
        'user_is_teacher': user_is_teacher,
        'user_is_student': user_is_student,
    }
    return render(request, 'activities/activity_list.html', context)


# --- CRÉATION D'ACTIVITÉ ---
@login_required
@teacher_required
def activity_create(request):
    if request.method == 'POST':
        form = ActivityForm(request.POST)
        if form.is_valid():
            activity = form.save(commit=False)
            activity.created_by = request.user
            
            generate_content = form.cleaned_data.get('generate_content', True)
            if generate_content:
                try:
                    duration = form.cleaned_data.get('duration', 1)
                    generated_content = generate_activity_content(activity.title, duration)
                    if generated_content:
                        activity.content = generated_content
                        messages.success(request, "Contenu généré avec succès par l'IA !")
                    else:
                        messages.warning(request, "L'IA n'a pas pu générer de contenu. Veuillez le saisir manuellement.")
                except Exception as e:
                    logger.error(f"Erreur lors de la génération du contenu: {str(e)}")
                    messages.warning(request, "Le contenu n'a pas pu être généré automatiquement. Veuillez le saisir manuellement.")
            
            activity.save()
            
            if generate_content and activity.content:
                GeneratedContent.objects.create(
                    activity=activity,
                    original_title=activity.title,
                    generated_content=activity.content,
                    prompt_used=f"Génération automatique pour: {activity.title} (durée: {duration} jour(s))"
                )
            
            messages.success(request, "Activité créée avec succès!")
            return redirect('activities:detail', pk=activity.pk)
        else:
            messages.error(request, "Veuillez corriger les erreurs ci-dessous.")
    else:
        form = ActivityForm()
    
    return render(request, 'activities/activity_form.html', {
        'form': form,
        'title': 'Créer une nouvelle activité'
    })


# --- MODIFICATION D'ACTIVITÉ ---
@login_required
@teacher_required
def activity_update(request, pk):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    if activity.created_by != request.user:
        messages.error(request, "Vous n'avez pas la permission de modifier cette activité.")
        return redirect('activities:detail', pk=activity.pk)
    
    if request.method == 'POST':
        form = ActivityForm(request.POST, instance=activity)
        if form.is_valid():
            activity = form.save(commit=False)
            generate_content = form.cleaned_data.get('generate_content', False)
            if generate_content:
                try:
                    duration = form.cleaned_data.get('duration', 1)
                    generated_content = generate_activity_content(activity.title, duration)
                    if generated_content:
                        activity.content = generated_content
                        GeneratedContent.objects.update_or_create(
                            activity=activity,
                            defaults={
                                'original_title': activity.title,
                                'generated_content': generated_content,
                                'prompt_used': f"Régénération pour: {activity.title} (durée: {duration} jour(s))"
                            }
                        )
                        messages.success(request, "Contenu régénéré avec succès par l'IA !")
                except Exception as e:
                    logger.error(f"Erreur lors de la régénération du contenu: {str(e)}")
                    messages.warning(request, "Le contenu n'a pas pu être régénéré automatiquement.")
            
            activity.save()
            messages.success(request, "Activité mise à jour avec succès!")
            return redirect('activities:detail', pk=activity.pk)
        else:
            messages.error(request, "Veuillez corriger les erreurs ci-dessous.")
    else:
        form = ActivityForm(instance=activity)
    
    return render(request, 'activities/activity_form.html', {
        'form': form,
        'title': f'Modifier "{activity.title}"',
        'activity': activity
    })


# --- SUPPRESSION D'ACTIVITÉ ---
@login_required
@teacher_required
def activity_delete(request, pk):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    if activity.created_by != request.user:
        messages.error(request, "Vous n'avez pas la permission de supprimer cette activité.")
        return redirect('activities:detail', pk=activity.pk)
    
    if request.method == 'POST':
        activity.is_active = False
        activity.save()
        messages.success(request, "Activité supprimée avec succès!")
        return redirect('activities:list')
    
    return render(request, 'activities/activity_confirm_delete.html', {
        'activity': activity
    })


# --- INSCRIPTION À UNE ACTIVITÉ ---
@login_required
@student_required
def enroll_activity(request, pk):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    if request.method == 'POST':
        form = EnrollmentForm(request.POST)
        if form.is_valid():
            if activity.is_user_enrolled(request.user):
                messages.warning(request, "Vous êtes déjà inscrit à cette activité.")
                return redirect('activities:detail', pk=activity.pk)
            
            if not activity.has_available_spots:
                messages.error(request, "Désolé, cette activité est complète.")
                return redirect('activities:detail', pk=activity.pk)
            
            enrollment = ActivityEnrollment(
                activity=activity,
                user=request.user,
                status=ActivityEnrollment.Status.CONFIRMED
            )
            enrollment.save()
            messages.success(request, "Inscription réussie !")
            return redirect('activities:detail', pk=activity.pk)
    else:
        form = EnrollmentForm()
    
    return render(request, 'activities/enroll_activity.html', {
        'activity': activity,
        'form': form
    })


# --- DÉSINSCRIPTION D'UNE ACTIVITÉ ---
@login_required
@student_required
def unenroll_activity(request, pk):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    if request.method == 'POST':
        try:
            enrollment = ActivityEnrollment.objects.get(
                activity=activity,
                user=request.user,
                is_active=True
            )
            enrollment.is_active = False
            enrollment.status = ActivityEnrollment.Status.CANCELLED
            enrollment.save()
            messages.success(request, "Désinscription réussie.")
        except ActivityEnrollment.DoesNotExist:
            messages.error(request, "Vous n'êtes pas inscrit à cette activité.")
    
    return redirect('activities:detail', pk=activity.pk)


# --- GÉNÉRATION DE CONTENU IA (AJAX + FORM) ---
@login_required
@teacher_required
@csrf_exempt
def generate_content(request):
    """Vue pour générer du contenu avec l'IA – compatible AJAX (JSON) et POST classique"""
    if request.method == 'POST':
        try:
            # Détecter le type de requête
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.content_type:
                data = json.loads(request.body)
                title = data.get('title', '').strip()
                duration = int(data.get('duration', 1))
            else:
                title = request.POST.get('title', '').strip()
                duration = int(request.POST.get('duration', 1))
            
            if not title:
                return JsonResponse({'success': False, 'error': 'Le titre est requis'}, status=400)
            
            print(f"Génération de contenu pour: '{title}', durée: {duration} jour(s)")
            
            generated_content = generate_activity_content(title, duration)
            
            if generated_content:
                return JsonResponse({
                    'success': True,
                    'content': generated_content,
                    'message': 'Contenu généré avec succès !'
                })
            else:
                return JsonResponse({
                    'success': False,
                    'error': 'Impossible de générer le contenu'
                }, status=500)
                
        except Exception as e:
            logger.error(f"Erreur lors de la génération de contenu: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': f'Erreur lors de la génération: {str(e)}'
            }, status=500)
    
    return JsonResponse({'success': False, 'error': 'Méthode non autorisée'}, status=405)


# --- GESTION DES MATÉRIELS DE TRAVAIL (ENSEIGNANTS) ---
@login_required
@teacher_required
def manage_work_materials(request, pk):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    if activity.created_by != request.user:
        messages.error(request, "Vous n'avez pas la permission de gérer les matériels de cette activité.")
        return redirect('activities:detail', pk=activity.pk)
    
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        file = request.FILES.get('file')
        
        if title and file:
            WorkMaterial.objects.create(
                activity=activity,
                title=title,
                description=description,
                file=file
            )
            messages.success(request, "Matériel ajouté avec succès !")
            return redirect('activities:manage_work_materials', pk=activity.pk)
        else:
            messages.error(request, "Veuillez remplir tous les champs obligatoires.")
    
    work_materials = WorkMaterial.objects.filter(activity=activity, is_active=True)
    
    return render(request, 'activities/manage_work_materials.html', {
        'activity': activity,
        'work_materials': work_materials
    })


# --- SUPPRESSION DE MATÉRIEL DE TRAVAIL ---
@login_required
@teacher_required
def delete_work_material(request, pk, material_id):
    activity = get_object_or_404(Activity, pk=pk, is_active=True)
    
    if activity.created_by != request.user:
        messages.error(request, "Accès refusé.")
        return redirect('activities:detail', pk=activity.pk)
    
    try:
        material = WorkMaterial.objects.get(id=material_id, activity=activity)
        material.is_active = False
        material.save()
        messages.success(request, "Matériel supprimé avec succès.")
    except WorkMaterial.DoesNotExist:
        messages.error(request, "Matériel non trouvé.")
    
    return redirect('activities:manage_work_materials', pk=activity.pk)


# --- MES ACTIVITÉS (ENSEIGNANTS) ---
@login_required
@teacher_required
def my_activities(request):
    """Affiche les activités créées par l'enseignant connecté"""
    activities = Activity.objects.filter(
        created_by=request.user, 
        is_active=True
    ).order_by('-created_at')
    
    context = {
        'activities': activities,
        'user_is_teacher': True,
    }
    return render(request, 'activities/my_activities.html', context)

# --- MES INSCRIPTIONS (ÉTUDIANTS) ---
@login_required
@student_required
def my_enrollments(request):
    """Affiche les activités auxquelles l'étudiant est inscrit"""
    enrollments = ActivityEnrollment.objects.filter(
        user=request.user, 
        is_active=True
    ).select_related('activity').order_by('-enrolled_at')
    
    context = {
        'enrollments': enrollments,
        'user_is_student': True,
    }
    return render(request, 'activities/my_enrollments.html', context)