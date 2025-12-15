from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from .forms import ProfileUpdateForm, SignUpForm, SignInForm


# 🔹 Inscription
def signup_view(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('signin')
    else:
        form = SignUpForm()
    return render(request, 'sign-up.html', {'form': form})


# 🔹 Connexion
class SignInView(LoginView):
    template_name = 'sign-in.html'
    authentication_form = SignInForm


# 🔹 Déconnexion
def logout_view(request):
    logout(request)
    return redirect('home')


# 🔹 Profil utilisateur
@login_required
def profile_view(request):
    user = request.user
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=user)
        if form.is_valid():
            form.save()
            return redirect('profile')
    else:
        form = ProfileUpdateForm(instance=user)
    return render(request, 'profile.html', {'form': form})

