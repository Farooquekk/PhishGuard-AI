import re

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from analytics.models import Cohort
from . import throttle
from .forms import (DeleteAccountForm, ProfileSettingsForm, SignupForm, StyledAuthenticationForm,
                    StyledPasswordChangeForm)
from .models import UserProfile

USERNAME_PATTERN = re.compile(r"^[\w.@+-]+$")


class PGLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        username = request.POST.get("username", "")
        if throttle.is_blocked(request, username):
            form = self.get_form()
            form.add_error(None, "Too many failed attempts. Wait 15 minutes and try again.")
            return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        throttle.reset(self.request, form.cleaned_data.get("username", ""))
        return super().form_valid(form)

    def form_invalid(self, form):
        throttle.record_failure(self.request, self.request.POST.get("username", ""))
        return super().form_invalid(form)


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("scenarios:dashboard")
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("scenarios:dashboard")
    else:
        form = SignupForm(initial={"cohort_code": request.GET.get("code", "")})
    return render(request, "accounts/signup.html", {"form": form})


@require_GET
def check_username(request):
    """Live availability check on the signup form (rate limited, JSON only)."""
    if throttle.rate_limit(request, "checkuser", 40, 60):
        return JsonResponse({"valid": False, "available": False, "suggestions": [], "limited": True}, status=429)
    username = request.GET.get("username", "").strip()
    if not username:
        return JsonResponse({"valid": False, "available": False, "suggestions": []})
    valid = bool(USERNAME_PATTERN.match(username)) and 3 <= len(username) <= 30
    available = valid and not User.objects.filter(username__iexact=username).exists()
    suggestions = []
    if valid and not available:
        base = re.sub(r"\d+$", "", username) or username
        i = 1
        while len(suggestions) < 3 and i <= 999:
            candidate = f"{base}{i:03d}"[:30]
            if not User.objects.filter(username__iexact=candidate).exists():
                suggestions.append(candidate)
            i += 1
    return JsonResponse({"valid": valid, "available": available, "suggestions": suggestions})


@login_required
def settings_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    initial = {"display_name": request.user.first_name, "persona": profile.persona,
               "show_on_leaderboard": profile.show_on_leaderboard, "research_opt_in": profile.research_opt_in,
               "cohort_code": profile.cohort.code if profile.cohort else ""}
    form = ProfileSettingsForm(initial=initial)
    password_form = StyledPasswordChangeForm(request.user)
    delete_form = DeleteAccountForm(request.user)

    if request.method == "POST":
        if "update_profile" in request.POST:
            form = ProfileSettingsForm(request.POST, request.FILES, initial=initial)
            if form.is_valid():
                cd = form.cleaned_data
                request.user.first_name = cd["display_name"]
                request.user.save(update_fields=["first_name"])
                profile.persona = cd["persona"]
                profile.show_on_leaderboard = cd["show_on_leaderboard"]
                profile.research_opt_in = cd["research_opt_in"]
                profile.cohort = Cohort.objects.filter(code=cd["cohort_code"]).first() if cd["cohort_code"] else None
                if cd.get("avatar"):
                    profile.avatar = cd["avatar"]
                profile.save()
                messages.success(request, "Settings saved.")
                return redirect("accounts:settings")
        elif "change_password" in request.POST:
            password_form = StyledPasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password changed.")
                return redirect("accounts:settings")
        elif "delete_account" in request.POST:
            delete_form = DeleteAccountForm(request.user, request.POST)
            if delete_form.is_valid():
                user = request.user
                logout(request)
                user.delete()
                messages.success(request, "Your account and all its data were deleted.")
                return redirect("scenarios:landing")
    return render(request, "accounts/settings.html", {
        "form": form, "password_form": password_form, "delete_form": delete_form, "profile": profile})


def guide_view(request):
    return render(request, "accounts/guide.html")


def privacy_view(request):
    return render(request, "accounts/privacy.html")
