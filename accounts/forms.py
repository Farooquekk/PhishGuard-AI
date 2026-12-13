from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone

from ai_engine.scenario_types import PERSONAS
from analytics.models import Cohort
from .models import UserProfile

PERSONA_CHOICES = [(k, v) for k, v in PERSONAS.items()]


class StyledAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update({"autocomplete": "username", "autofocus": True})
        self.fields["password"].widget.attrs.update({"autocomplete": "current-password"})


class SignupForm(UserCreationForm):
    """Username and password, a name for the certificate, and clear consent choices. No email."""

    certificate_name = forms.CharField(max_length=80, label="Full name",
                                       help_text="Printed on your certificate exactly as you type it.")
    persona = forms.ChoiceField(choices=PERSONA_CHOICES, required=False, label="Your role",
                                help_text="Makes the practice incidents more relevant to you.")
    industry = forms.ChoiceField(choices=[("", "Prefer not to say")] + UserProfile.INDUSTRY_CHOICES,
                                 required=False, label="Industry (optional)")
    cohort_code = forms.CharField(max_length=12, required=False, label="Class or team code (optional)")
    agree_terms = forms.BooleanField(required=True, label="I have read the privacy notice")
    research_opt_in = forms.BooleanField(required=False, label="Include my anonymised results in the research study")

    class Meta:
        model = User
        fields = ["certificate_name", "username", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = "3 to 30 letters, numbers or . _ + -"
        self.fields["username"].widget.attrs.update({"autocomplete": "username"})
        self.fields["password1"].help_text = "At least 8 characters."
        self.fields["password1"].widget.attrs.update({"autocomplete": "new-password"})
        self.fields["password2"].widget.attrs.update({"autocomplete": "new-password"})

    def clean_username(self):
        username = self.cleaned_data["username"]
        if not 3 <= len(username) <= 30:
            raise ValidationError("Use between 3 and 30 characters.")
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("That username is already taken.")
        return username

    def clean_certificate_name(self):
        return " ".join(self.cleaned_data["certificate_name"].split())

    def clean_cohort_code(self):
        code = self.cleaned_data.get("cohort_code", "").strip().upper()
        if code and not Cohort.objects.filter(code=code).exists():
            raise ValidationError("We could not find that code. Check it with your instructor.")
        return code

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["certificate_name"]
        user.last_name = ""
        if commit:
            user.save()
            code = self.cleaned_data.get("cohort_code")
            UserProfile.objects.update_or_create(user=user, defaults=dict(
                industry=self.cleaned_data.get("industry", ""),
                persona=self.cleaned_data.get("persona") or "general",
                consented_at=timezone.now(), research_opt_in=self.cleaned_data.get("research_opt_in", False),
                cohort=Cohort.objects.filter(code=code).first() if code else None))
        return user


class ProfileSettingsForm(forms.Form):
    display_name = forms.CharField(max_length=80, label="Name on certificate")
    persona = forms.ChoiceField(choices=PERSONA_CHOICES, label="Your role")
    show_on_leaderboard = forms.BooleanField(required=False, label="Show my username on the leaderboard")
    research_opt_in = forms.BooleanField(required=False, label="Include my anonymised results in the research study")
    cohort_code = forms.CharField(max_length=12, required=False, label="Class or team code")
    avatar = forms.ImageField(required=False, label="Profile picture")

    def clean_display_name(self):
        return " ".join(self.cleaned_data["display_name"].split())

    def clean_cohort_code(self):
        code = self.cleaned_data.get("cohort_code", "").strip().upper()
        if code and not Cohort.objects.filter(code=code).exists():
            raise ValidationError("We could not find that code.")
        return code

    def clean_avatar(self):
        from django.conf import settings
        f = self.cleaned_data.get("avatar")
        if f and f.size > settings.AVATAR_MAX_BYTES:
            raise ValidationError("Choose an image under 1 MB.")
        return f


class StyledPasswordChangeForm(PasswordChangeForm):
    pass


class DeleteAccountForm(forms.Form):
    password = forms.CharField(widget=forms.PasswordInput, label="Confirm your password")

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_password(self):
        if not self.user.check_password(self.cleaned_data["password"]):
            raise ValidationError("That password is not correct.")
        return self.cleaned_data["password"]
