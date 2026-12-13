import random

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render

from submissions.models import Submission
from .analysis import get_user_improvement
from .models import (KnowledgeQuestion, KnowledgeResponse, PreTestConfidence, QuestionnaireResponse)

LIKERT_FIELDS = [
    ("confidence_before", "Before using this platform, how confident were you at spotting phishing?"),
    ("confidence_after", "After using this platform, how confident are you now?"),
    ("perceived_realism", "How realistic did the practice incidents feel?"),
    ("feedback_usefulness", "How useful was the feedback after each incident?"),
    ("difficulty_appropriateness", "How well matched was the difficulty to your skill level?"),
    ("engagement_level", "How engaging did the training feel?"),
    ("trust_in_ai_feedback", "How much did you trust the grading and feedback?"),
    ("likelihood_to_apply_in_real_life", "How likely are you to apply these skills in real life?"),
    ("preference_over_static_training", "How much do you prefer this to traditional slide-based training?"),
    ("likelihood_to_recommend", "How likely are you to recommend this to a colleague or classmate?"),
]
TYPE_CHOICES = KnowledgeQuestion.ATTACK_TYPE_CHOICES


class SurveyForm(forms.Form):
    hardest_type = forms.ChoiceField(choices=TYPE_CHOICES)
    easiest_type = forms.ChoiceField(choices=TYPE_CHOICES)
    previously_fell_for_phishing = forms.ChoiceField(choices=[("yes", "Yes"), ("no", "No")])
    additional_comments = forms.CharField(required=False, max_length=2000)

    def __init__(self, *args, skip_before=False, **kwargs):
        super().__init__(*args, **kwargs)
        for name, _ in LIKERT_FIELDS:
            if skip_before and name == "confidence_before":
                continue
            self.fields[name] = forms.IntegerField(min_value=1, max_value=5)


def _is_research(user):
    profile = getattr(user, "profile", None)
    return bool(profile and profile.research_opt_in)


def _ordered_questions(user):
    """Same questions for everyone, option positions shuffled per person (but stable pre to post)."""
    out = []
    for q in KnowledgeQuestion.objects.all():
        letters = ["a", "b", "c", "d"]
        random.Random(user.pk * 1009 + q.pk).shuffle(letters)
        out.append({"q": q, "options": [(l, getattr(q, f"option_{l}")) for l in letters]})
    return out


def _save_answers(request, phase):
    questions = list(KnowledgeQuestion.objects.all())
    answers = {}
    for q in questions:
        val = request.POST.get(f"q_{q.id}", "")
        if val not in ("a", "b", "c", "d"):
            return None
        answers[q.id] = val
    with transaction.atomic():
        for q in questions:
            KnowledgeResponse.objects.update_or_create(
                user=request.user, question=q, phase=phase, defaults={"selected_option": answers[q.id]})
    return answers


def _count(user, phase):
    return KnowledgeResponse.objects.filter(user=user, phase=phase).count()


@login_required
def pretest(request):
    if not _is_research(request.user):
        messages.info(request, "The pre-assessment is for research participants. You can change this in Settings.")
        return redirect("scenarios:dashboard")
    total = KnowledgeQuestion.objects.count()
    if _count(request.user, "pre") >= total:
        return redirect("scenarios:dashboard")
    if request.method == "POST":
        try:
            conf = int(request.POST.get("confidence", ""))
        except ValueError:
            conf = 0
        if not 1 <= conf <= 5 or _save_answers(request, "pre") is None:
            messages.error(request, "Please answer every question and rate your confidence.")
        else:
            PreTestConfidence.objects.update_or_create(user=request.user, defaults={"confidence": conf})
            messages.success(request, "Baseline saved. Now for the practice incidents.")
            return redirect("scenarios:dashboard")
    return render(request, "questionnaire/quiz.html", {
        "items": _ordered_questions(request.user), "phase": "pre", "ask_confidence": True,
        "heading": "Baseline check", "subheading": "Ten questions before you train. Answer honestly: this is your starting point, not a grade."})


@login_required
def posttest(request):
    if not _is_research(request.user):
        return redirect("scenarios:dashboard")
    done_types = set(Submission.objects.filter(user=request.user).values_list("scenario__scenario_type", flat=True))
    if len(done_types) < 5:
        messages.info(request, "Finish all five attack types before the final check.")
        return redirect("scenarios:dashboard")
    total = KnowledgeQuestion.objects.count()
    if _count(request.user, "post") >= total:
        return redirect("questionnaire:results")
    if request.method == "POST":
        if _save_answers(request, "post") is None:
            messages.error(request, "Please answer every question.")
        else:
            from certificates.services import issue_certificate_if_eligible
            issue_certificate_if_eligible(request.user)
            return redirect("questionnaire:results")
    return render(request, "questionnaire/quiz.html", {
        "items": _ordered_questions(request.user), "phase": "post", "ask_confidence": False,
        "heading": "Final check", "subheading": "The same ten questions again, now that you have trained."})


@login_required
def results(request):
    total = KnowledgeQuestion.objects.count()
    if not _is_research(request.user) or _count(request.user, "post") < total:
        return redirect("scenarios:dashboard")
    pre = {r.question_id: r for r in KnowledgeResponse.objects.filter(user=request.user, phase="pre")}
    post = {r.question_id: r for r in KnowledgeResponse.objects.filter(user=request.user, phase="post")}
    rows = []
    for q in KnowledgeQuestion.objects.all():
        rows.append({"q": q, "pre": pre.get(q.id), "post": post.get(q.id),
                     "correct_text": getattr(q, f"option_{q.correct_option}")})
    return render(request, "questionnaire/results.html", {"rows": rows, "score": get_user_improvement(request.user)})


@login_required
def survey(request):
    if hasattr(request.user, "questionnaire_response"):
        return redirect("certificates:status")
    if not _is_research(request.user):
        return redirect("certificates:status")
    if _count(request.user, "post") < KnowledgeQuestion.objects.count():
        return redirect("questionnaire:posttest")
    pre_conf = getattr(request.user, "pre_confidence", None)
    form = SurveyForm(request.POST or None, skip_before=bool(pre_conf))
    if request.method == "POST" and form.is_valid():
        cd = form.cleaned_data
        data = {name: cd[name] for name, _ in LIKERT_FIELDS if name in cd}
        if pre_conf:
            data["confidence_before"] = pre_conf.confidence
        QuestionnaireResponse.objects.create(
            user=request.user, hardest_type=cd["hardest_type"], easiest_type=cd["easiest_type"],
            previously_fell_for_phishing=cd["previously_fell_for_phishing"] == "yes",
            additional_comments=cd.get("additional_comments", ""), **data)
        messages.success(request, "Thank you. Your answers are saved.")
        return redirect("certificates:status")
    fields = [(n, t) for n, t in LIKERT_FIELDS if not (pre_conf and n == "confidence_before")]
    return render(request, "questionnaire/survey.html", {
        "likert_fields": fields, "type_choices": TYPE_CHOICES, "errors": form.errors if request.method == "POST" else None})
