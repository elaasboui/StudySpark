from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import Http404, JsonResponse

# Remove: from sched import Event (wrong)
# Remove: from events.forms import EventForm (unused here)
# Delete the entire def event_list(request): block
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import Http404, JsonResponse
from course.models import Course # Import the Course model

def index(request):
    return render(request, 'index.html')



@login_required
def flat_page(request, page: str):
    allowed = {
        'index.html', 'about-us.html', 'courses.html', 'course-list.html', 'course-details.html',
        'cart.html', 'checkout.html', 'event.html', 'event-details.html',
        'instructor.html', 'instructor-2.html', 'instructor-details.html',
        'wishlist.html', 'sign-in.html', 'sign-up.html', 'faq.html', '404.html',
        'blog.html', 'blog-details.html', 'contact.html', 'index-2.html', 'index-3.html', 'profile.html'
    }

    if page not in allowed:
        raise Http404()

    if (
        page == 'blog.html'
        and request.method == 'POST'
        and request.headers.get('x-requested-with') == 'XMLHttpRequest'
    ):
        user = request.user
        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)
        user.email = request.POST.get('email', user.email)
        user.save()

        return JsonResponse({
            'success': True,
            'message': '✅ Profil mis à jour avec succès !',
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email
        })

    if page == 'blog.html' and request.method == 'POST' and 'delete_profile' in request.POST:
        user = request.user
        user.delete()
        messages.success(request, "🗑️ Votre profil a été supprimé avec succès.")
        return redirect('home')

    return render(request, page)
