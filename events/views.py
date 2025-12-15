import json
import urllib
from django.http import Http404, JsonResponse
from django.shortcuts import render, get_object_or_404
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from django.http import HttpResponse
from django.core.paginator import Paginator


from accounts.models import User
from .models import Event
from .forms import EventForm
from django.contrib import messages
import logging
from django.views.decorators.csrf import csrf_exempt
import stripe
from django.conf import settings
from .models import EventComment
from django.urls import reverse
import google.generativeai as genai
from .models import  ParticipationRequest
from PIL import Image, ImageDraw, ImageFont
import os
import requests,shutil
from urllib.request import urlopen



from django.core.files.base import ContentFile

stripe.api_key = settings.STRIPE_SECRET_KEY


COHERE_API_KEY = "04z1kaux1ifXOElHxS68ModqoJyzYeoeYZIs7xE6"
UNSPLASH_ACCESS_KEY = "mqb0ubCrwYij_xeQBc_U4HjNaMOPw64grKEe9oXyBMo"


# Set up logging
logger = logging.getLogger(__name__)
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from .models import Event
from django.contrib.auth import get_user_model
import random
import string
from urllib.request import urlretrieve
from django.core.files import File
import uuid


User = get_user_model()  # ✅ Utilise ton modèle custom (accounts.User)
def event_list(request):
    events = Event.objects.all()
    User = get_user_model()
    users = User.objects.all()

    form_errors = {}

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()
        location = request.POST.get("location", "").strip()
        type_ = request.POST.get("type", "").strip()
        discount = request.POST.get("discount") or 0
        participants = request.POST.get("participants", "").strip()
        date = request.POST.get("date", "").strip()
        price = request.POST.get("price") or 0
        image = request.FILES.get("image")
        generated_image_url = request.POST.get("generated_image_url", "").strip()

        # ✅ Validation manuelle des champs obligatoires
        required_fields = {
            "title": title,
            "description": description,
            "location": location,
            "type": type_,
            "date": date,
        }

        for field, value in required_fields.items():
            if not value:
                form_errors[field] = "Ce champ est obligatoire."

        # Si erreurs → on affiche les messages et on reste sur la page
        if form_errors:
            messages.error(request, "Veuillez remplir tous les champs obligatoires.")
        else:
            # --- Si aucune image uploadée mais URL générée ---
            if not image and generated_image_url:
                try:
                    response = requests.get(generated_image_url)
                    response.raise_for_status()
                    filename = generated_image_url.split("/")[-1].split("?")[0] or "event.jpg"
                    image = ContentFile(response.content, name=filename)
                except Exception as e:
                    messages.error(request, f"Impossible de récupérer l'image : {e}")
                    return redirect('event_list')

            # --- Création de l'événement ---
            try:
                Event.objects.create(
                    title=title,
                    description=description,
                    location=location,
                    type=type_,
                    discount=float(discount),
                    participants=participants,
                    date=date,
                    price=float(price),
                    image=image,
                    organizer=request.user
                )
                messages.success(request, "Événement créé avec succès !")
                return redirect('event_list')
            except Exception as e:
                messages.error(request, f"Erreur lors de la création : {e}")
                return redirect('event_list')
            
    my_events = request.GET.get('my_events')
    if my_events and request.user.is_authenticated:
      events = events.filter(organizer=request.user)
    # --- Filtres GET ---
    search_query = request.GET.get('search', '').strip()
    selected_locations = request.GET.getlist('location')
    selected_types = request.GET.getlist('type')
    price_min = request.GET.get('price_min', '').strip()
    price_max = request.GET.get('price_max', '').strip()

    if search_query:
        events = events.filter(title__icontains=search_query)
    if selected_locations:
        events = events.filter(location__in=selected_locations)
    if selected_types:
        events = events.filter(type__in=selected_types)
    if price_min:
        try:
            events = events.filter(price__gte=float(price_min))
        except ValueError:
            pass
    if price_max:
        try:
            events = events.filter(price__lte=float(price_max))
        except ValueError:
            pass

    locations = Event.objects.values_list('location', flat=True).distinct()
    types = Event.objects.values_list('type', flat=True).distinct()
    # Après avoir filtré les événements
    paginator = Paginator(events, 6)  # 6 événements par page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    context = {
        'events': events,
        'users': users,
        'locations': locations,
        'types': types,
        'selected_locations': selected_locations,
        'selected_types': selected_types,
        'search': search_query,
        'price_min': price_min,
        'price_max': price_max,
        'form_errors': form_errors, 
        'page_obj': page_obj,

    }

    return render(request, 'event.html', context)



def event_detail_html(request):
    event_id = request.GET.get("id")
    if not event_id:
        messages.error(request, "Aucun identifiant d'événement fourni.")
        return redirect('event_list')

    event = get_object_or_404(Event, id=event_id)
    users = User.objects.all()
    requests_received = []

    # Pour l'organisateur : récupérer toutes les demandes pending
    if request.user.is_authenticated and request.user == event.organizer:
        requests_received = ParticipationRequest.objects.filter(event=event, status='pending')

    # Pour l'utilisateur connecté : récupérer sa demande s'il en a une
    user_request = None
    if request.user.is_authenticated and request.user != event.organizer:
        try:
            user_request = ParticipationRequest.objects.get(event=event, user=request.user)
        except ParticipationRequest.DoesNotExist:
            user_request = None

    # Mise à jour de l'événement si POST
    if request.method == "POST":
        event.title = request.POST.get("title")
        event.description = request.POST.get("description")
        event.location = request.POST.get("location")
        event.type = request.POST.get("type")
        event.organizer = request.user
        event.discount = float(request.POST.get("discount") or 0)
        event.participants = request.POST.get("participants")
        event.date = request.POST.get("date")
        event.price = float(request.POST.get("price") or 0)

        if request.FILES.get("image"):
            event.image = request.FILES.get("image")

        event.save()
        messages.success(request, "✅ Event updated successfully!")
        return redirect(f'/event-details.html?id={event.id}')

    # Calcul du prix après remise
    discounted_price = event.price
    if event.discount:
        discounted_price = event.price * (1 - event.discount / 100)
    if discounted_price <= 0:
        discounted_price = 0

    return render(request, 'event-details.html', {
        'event': event,
        'users': users,
        'discounted_price': round(discounted_price, 2),
        'STRIPE_PUBLIC_KEY': settings.STRIPE_PUBLIC_KEY,
        'requests_received': requests_received,
        'user_request': user_request,  # ✅ Pour gérer le bouton request/status
    })

# Delete Event
def event_delete(request, event_id):
    event = get_object_or_404(Event, id=event_id)
    
    if request.method == 'POST':
        event.delete()
        messages.success(request, "Event deleted successfully!")
        return redirect('event_list')
    
    return render(request, 'events/event_confirm_delete.html', {'event': event})


from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
import stripe
from .models import Event

@csrf_exempt
def create_payment_intent(request, event_id):
    if request.method == "POST":
        try:
            event = Event.objects.get(id=event_id)
            
            # Calculer le prix après réduction
            if event.discount and event.discount > 0:
                discounted_price = event.price * (1 - event.discount / 100)
            else:
                discounted_price = event.price
            
            amount = int(discounted_price * 100)  # convertir en centimes
            
            payment_intent = stripe.PaymentIntent.create(
                amount=amount,
                currency="usd",
                automatic_payment_methods={"enabled": True},
            )
            return JsonResponse({"clientSecret": payment_intent.client_secret})
        
        except Event.DoesNotExist:
            return JsonResponse({"error": "Event not found"}, status=404)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)

    return JsonResponse({"error": "Invalid request"}, status=400)


# Ajouter un commentaire
def add_comment(request, event_id):
    event = get_object_or_404(Event, id=event_id)
    if request.method == "POST":
        # Empêcher l'organisateur de commenter son propre événement
        if event.organizer == request.user:
            messages.error(request, "Vous ne pouvez pas commenter votre propre événement.")
            return redirect(f'/event-details.html?id={event.id}')

        content = request.POST.get("content", "").strip()
        if content:
            EventComment.objects.create(
                event=event,
                user=request.user,
                content=content
            )
            messages.success(request, "Commentaire ajouté !")
            print(f"Création commentaire pour event {event.id} par {request.user.id}")

        else:
            messages.error(request, "Le commentaire est vide.")
    return redirect(f'/event-details.html?id={event.id}')

# Liker un commentaire
def like_comment(request, comment_id):
    comment = get_object_or_404(EventComment, id=comment_id)
    if request.user in comment.likes.all():
        comment.likes.remove(request.user)
    else:
        comment.likes.add(request.user)
        comment.dislikes.remove(request.user)  # retirer le dislike si présent
    return redirect(request.META.get('HTTP_REFERER', '/'))

# Disliker un commentaire
def dislike_comment(request, comment_id):
    comment = get_object_or_404(EventComment, id=comment_id)
    if request.user in comment.dislikes.all():
        comment.dislikes.remove(request.user)
    else:
        comment.dislikes.add(request.user)
        comment.likes.remove(request.user)  # retirer le like si présent
    return redirect(request.META.get('HTTP_REFERER', '/'))


def delete_comment(request, comment_id):
    comment = get_object_or_404(EventComment, id=comment_id)
    event = comment.event

    # Vérifier si l'utilisateur peut supprimer : auteur ou propriétaire de l'événement
    if request.user == comment.user or request.user == event.user:
        comment.delete()
        messages.success(request, "Commentaire supprimé avec succès.")
    else:
        messages.error(request, "Vous n'avez pas la permission de supprimer ce commentaire.")

    return redirect('event_detail') + f'?id={event.id}'

@csrf_exempt
def generate_description(request):
    """
    Génère automatiquement une description d'événement via Gemini
    à partir du titre envoyé par AJAX.
    """
    import json
    title = request.POST.get("title", "").strip()
    if not title:
        return JsonResponse({"error": "Titre requis"}, status=400)

    try:
        # Configurer Gemini
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-2.5-flash")

        # Génération
        prompt = f"""
        Génère une courte description marketing pour un événement intitulé "{title}".
        Utilise un ton positif, engageant et professionnel.
        """
        response = model.generate_content(prompt)
        description = response.text.strip()

        return JsonResponse({"description": description})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)
    



def request_participation(request, event_id):
    event = get_object_or_404(Event, id=event_id)

    # Empêche l'organisateur de participer à son propre événement
    if event.organizer == request.user:
        messages.warning(request, "You cannot request participation for your own event.")
        return redirect(f'/event-details.html?id={event.id}')

    # Vérifie si une demande existe déjà
    if ParticipationRequest.objects.filter(event=event, user=request.user).exists():
        messages.info(request, "You have already requested participation for this event.")
        return redirect(f'/event-details.html?id={event.id}')

    # Crée une nouvelle demande
    ParticipationRequest.objects.create(event=event, user=request.user)
    messages.success(request, "Your participation request has been sent.")
    return redirect(f'/event-details.html?id={event.id}')


def handle_request(request, request_id, action):
    participation_request = get_object_or_404(ParticipationRequest, id=request_id)
    event = participation_request.event  # plus lisible

    # Vérifie que l'utilisateur est bien l'organisateur de cet événement
    if event.organizer != request.user:
        messages.error(request, "You cannot manage this request.")
        return redirect(f'/event-details.html?id={event.id}')

    # Gestion des actions
    if action == 'accept' and participation_request.status == 'pending':
        if event.participants > 0:
            participation_request.status = 'accepted'
            event.participants -= 1
            event.save()
            messages.success(request, f"Accepted {participation_request.user.username}'s request ")
        else:
            messages.warning(request, "No more available spots.")
    elif action == 'reject':
        participation_request.status = 'rejected'
        messages.info(request, f"Rejected {participation_request.user.username}'s request ")

    participation_request.save()
    return redirect(f'/event-details.html?id={event.id}')

def generate_certificate(request, event_id):
    event = get_object_or_404(Event, id=event_id)

    # Cas gratuit : on vérifie ParticipationRequest
    if event.price == 0:
        participation = get_object_or_404(
            ParticipationRequest,
            event=event,
            user=request.user,
            status='accepted'
        )

    # Cas payant : on vérifie si paiement réussi via session
    else:
        payment_key = f"payment_success_{event.id}"
        if not request.session.get(payment_key, False):
            return HttpResponse(
                " Paiement requis pour générer le certificat",
                status=403
            )

    # Génération du PDF
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="certificate_{event.id}_{request.user.username}.pdf"'

    p = canvas.Canvas(response, pagesize=A4)
    width, height = A4

    # Couleurs et styles
    border_color = colors.HexColor("#5392FB")  # Bleu StudySpark
    title_color = colors.HexColor("#333333")
    subtitle_color = colors.HexColor("#555555")

    # Bordure
    p.setStrokeColor(border_color)
    p.setLineWidth(4)
    p.rect(2*cm, 2*cm, width-4*cm, height-4*cm)

    # Titre
    p.setFont("Helvetica-Bold", 34)
    p.setFillColor(title_color)
    p.drawCentredString(width/2, height-6*cm, "Certificate of Participation")

    # Sous-titre
    p.setFont("Helvetica", 22)
    p.setFillColor(subtitle_color)
    p.drawCentredString(width/2, height-8*cm, f"Presented to {request.user.get_full_name()}")
    p.drawCentredString(width/2, height-9.5*cm, "For successfully participating in")

    # Nom de l'événement
    p.setFont("Helvetica-Bold", 26)
    p.setFillColor(border_color)
    p.drawCentredString(width/2, height-11*cm, f"{event.title}")

    # Date
    p.setFont("Helvetica-Oblique", 18)
    p.setFillColor(subtitle_color)
    p.drawCentredString(width/2, height-13*cm, f"Date: {event.date.strftime('%d %B %Y')}")

    # Ligne de séparation
    p.setLineWidth(1.5)
    p.line(5*cm, height-14*cm, width-5*cm, height-14*cm)

    # Logo StudySpark (optionnel)
    try:
        p.drawImage(
            "static/assets/img/logo/image.png",
            width-6*cm, 2*cm,
            width=100, height=50,
            preserveAspectRatio=True
        )
    except:
        pass

    p.showPage()
    p.save()
    return response


@csrf_exempt
def generate_event_image(request):
    if request.method == "POST":
        title = request.POST.get("title")
        if not title:
            return JsonResponse({"error": "Title is required"}, status=400)

        try:
            query = title.replace(" ", "+")
            url = f"https://api.unsplash.com/photos/random?query={query}&orientation=landscape&client_id={UNSPLASH_ACCESS_KEY}"
            response = requests.get(url)

            print("📡 Unsplash status:", response.status_code)
            print("📩 Unsplash response:", response.text[:300])  # affichera la réponse partielle

            if response.status_code == 200:
                data = response.json()
                image_url = data["urls"]["regular"]
                return JsonResponse({"image_url": image_url})
            else:
                return JsonResponse({
                    "error": f"Unsplash error {response.status_code}",
                    "details": response.text
                }, status=response.status_code)

        except Exception as e:
            import traceback
            traceback.print_exc()  # 🔍 affichera l’erreur complète dans la console
            return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"error": "Invalid request"}, status=400)




@csrf_exempt
def generate_meet_link(request):
    if request.method == "POST":
        import json
        data = json.loads(request.body)
        title = data.get("title", "event")
        # Génère un pseudo-lien Google Meet aléatoire
        random_code = ''.join(random.choices(string.ascii_letters + string.digits, k=10))
        meet_link = f"https://meet.google.com/{random_code}"
        return JsonResponse({"meet_link": meet_link})
    return JsonResponse({"error": "Invalid request"}, status=400)






