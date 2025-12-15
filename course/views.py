from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.utils.decorators import method_decorator
from .models import Course, CourseReview
from .forms import CourseForm
from .utils import rewrite_text_with_openai, rewrite_text_with_gemini, rewrite_text

# Liste des cours
# views.py

def course_list(request):
    search_query = request.GET.get('search', '')
    sort_by = request.GET.get('sort', 'created_at')
    category = request.GET.get('category', '')

    courses = Course.objects.all()

    if search_query:
        courses = courses.filter(title__icontains=search_query)

    if category:
        courses = courses.filter(category=category)

    if sort_by == 'price_low':
        courses = courses.order_by('price')
    elif sort_by == 'price_high':
        courses = courses.order_by('-price')
    elif sort_by == 'rating':
        courses = courses.order_by('-rating')
    else:
        courses = courses.order_by('-created_at')

    paginator = Paginator(courses, 6)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    categories = Course.CATEGORY_CHOICES

    context = {
        'courses': page_obj,
        'total_courses': courses.count(),
        'categories': categories,
        'search_query': search_query,
        'sort_by': sort_by,
        'category': category,
    }
    return render(request, 'courses.html', context)
# Modifier un cours
@login_required
def course_update_view(request, pk):
    course = get_object_or_404(Course, pk=pk, teacher=request.user)
    if request.method == 'POST':
        form = CourseForm(request.POST, request.FILES, instance=course)
        if form.is_valid():
            form.save()
            return redirect('courses')
    else:
        form = CourseForm(instance=course)
    return render(request, 'courses/course_form.html', {'form': form})

# Supprimer un cours
@login_required
def course_delete_view(request, pk):
    course = get_object_or_404(Course, pk=pk, teacher=request.user)
    if request.method == 'POST':
        course.delete()
        return redirect('courses')
    return render(request, 'courses/course_confirm_delete.html', {'course': course})



@login_required
def add_course(request):
    if not hasattr(request.user, 'role') or request.user.role != 'teacher':
        return redirect('courses')  # Seuls les enseignants peuvent ajouter

    if request.method == 'POST':
        form = CourseForm(request.POST, request.FILES)
        if form.is_valid():
            course = form.save(commit=False)
            course.teacher = request.user  # 👈 important
            course.save()
            print("✅ Course saved:", course.title)
            return redirect('courses')
        else:
            print("❌ Form errors:", form.errors)
            print("Form data:", request.POST)
            print("Files:", request.FILES)
    else:
        form = CourseForm()

    return render(request, 'add_course.html', {'form': form})


def course_grid_view(request):
    courses = Course.objects.all()
    return render(request, 'course_grid.html', {'courses': courses})

def course_detail_view(request, id):
    course = get_object_or_404(Course, pk=id)
    related_courses = Course.objects.filter(category=course.category).exclude(pk=id)[:3]
    return render(request, 'course-details.html', {'course': course, 'related_courses': related_courses})

@login_required
def improve_description(request):
    if request.method == 'POST' and getattr(request.user, 'role', None) == 'teacher':
        description = (request.POST.get('description') or '').strip()
        if description:
            # Prefer Gemini when API key is configured; fallback to OpenAI/local
            improved = rewrite_text_with_gemini(description)
            if not improved or improved.strip() == description:
                improved = rewrite_text_with_openai(description)
            if not improved:
                improved = rewrite_text(description)
            return JsonResponse({'improved_description': improved})
    return JsonResponse({'error': 'Invalid request'}, status=400)

@csrf_exempt
def translate_description(request):
    if request.method == 'POST':
        description = request.POST.get('description', '')
        target_lang = request.POST.get('target_lang', 'en')

        if description:
            from .utils import translate_text
            translated_description = translate_text(description, target_lang)
            return JsonResponse({'translated_description': translated_description})
    return JsonResponse({'error': 'Invalid request'}, status=400)

@login_required
@require_POST
def like_course(request, course_id):
    if request.user.role != 'student':
        return JsonResponse({'error': 'Seuls les étudiants peuvent liker'}, status=403)

    course = get_object_or_404(Course, id=course_id)

    if request.user in course.users_liked.all():
        course.users_liked.remove(request.user)
    else:
        course.users_liked.add(request.user)
        if request.user in course.users_disliked.all():
            course.users_disliked.remove(request.user)

    course.likes = course.users_liked.count()
    course.dislikes = course.users_disliked.count()
    course.save(update_fields=['likes', 'dislikes'])

    return JsonResponse({
        'likes': course.likes,
        'dislikes': course.dislikes,
        'liked': True,
        'disliked': False
    })


@login_required
@require_POST
def dislike_course(request, course_id):
    if request.user.role != 'student':
        return JsonResponse({'error': 'Seuls les étudiants peuvent disliker'}, status=403)

    course = get_object_or_404(Course, id=course_id)

    if request.user in course.users_disliked.all():
        course.users_disliked.remove(request.user)
    else:
        course.users_disliked.add(request.user)
        if request.user in course.users_liked.all():
            course.users_liked.remove(request.user)

    course.likes = course.users_liked.count()
    course.dislikes = course.users_disliked.count()
    course.save(update_fields=['likes', 'dislikes'])

    return JsonResponse({
        'likes': course.likes,
        'dislikes': course.dislikes,
        'liked': False,
        'disliked': True
    })


@login_required
@require_POST
def add_review(request, course_id):
    if request.user.role != 'student':
        return JsonResponse({'error': 'Seuls les étudiants peuvent laisser un avis'}, status=403)

    course = get_object_or_404(Course, id=course_id)
    rating = request.POST.get('rating')
    comment = request.POST.get('comment', '').strip()

    if not rating or not rating.isdigit() or int(rating) not in range(1, 6):
        return JsonResponse({'error': 'Note invalide (1 à 5)'}, status=400)
    if len(comment) < 10:
        return JsonResponse({'error': 'Commentaire trop court'}, status=400)

    review, created = CourseReview.objects.update_or_create(
        course=course,
        user=request.user,
        defaults={'rating': int(rating), 'comment': comment}
    )

    return JsonResponse({
        'success': True,
        'message': 'Avis publié !' if created else 'Avis mis à jour !'
    })


def get_course_reviews(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    reviews = course.reviews.all()[:10]
    data = [{
        'user': r.user.get_full_name() or r.user.username,
        'rating': r.rating,
        'comment': r.comment,
        'created_at': r.created_at.strftime("%d %b %Y")
    } for r in reviews]
    return JsonResponse({'reviews': data})


@login_required
def get_user_reaction(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    return JsonResponse({
        'liked': request.user in course.users_liked.all(),
        'disliked': request.user in course.users_disliked.all(),
        'likes': course.likes,
        'dislikes': course.dislikes
    })


def download_pdf(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    if course.pdf:
        response = HttpResponse(course.pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{course.title}.pdf"'
        return response
    else:
        return HttpResponse("PDF not found", status=404)
