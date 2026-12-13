from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import research
from .models import Cohort


def is_instructor(user):
    return user.is_authenticated and (user.is_staff or user.groups.filter(name="Instructors").exists())


def instructor_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_instructor(request.user):
            raise Http404()  # do not reveal that the page exists
        return view(request, *args, **kwargs)
    return wrapper


def _cohort_for(user, pk):
    cohort = get_object_or_404(Cohort, pk=pk)
    if not user.is_staff and cohort.owner_id != user.id:
        raise Http404()
    return cohort


@instructor_required
def home(request):
    cohorts = Cohort.objects.all() if request.user.is_staff else Cohort.objects.filter(owner=request.user)
    items = [{"cohort": c, "members": c.members.count()} for c in cohorts]
    return render(request, "analytics/home.html", {"items": items})


@instructor_required
@require_POST
def create_cohort(request):
    name = " ".join(request.POST.get("name", "").split())[:80]
    if len(name) < 3:
        messages.error(request, "Give the class a name of at least 3 characters.")
    else:
        cohort = Cohort.objects.create(name=name, owner=request.user)
        messages.success(request, f"Created {cohort.name}. Share the code {cohort.code} with students.")
    return redirect("analytics:home")


@instructor_required
def cohort_detail(request, pk):
    cohort = _cohort_for(request.user, pk)
    users = research.participants(cohort)
    return render(request, "analytics/cohort.html", {
        "cohort": cohort, "members": research.member_rows(cohort), "perf": research.type_performance(users),
        "pre_post": research.pre_post(cohort), "misses": research.flag_miss_rates(users)})


@instructor_required
def cohort_export(request, pk, kind):
    cohort = _cohort_for(request.user, pk)
    return _csv_response(kind, cohort, f"cohort-{cohort.code}-{kind}.csv")


@instructor_required
def research_overview(request):
    if not request.user.is_staff:
        raise Http404()
    users = research.participants()
    return render(request, "analytics/research.html", {
        "n_participants": users.count(), "pre_post": research.pre_post(), "perf": research.type_performance(users),
        "misses": research.flag_miss_rates(users), "provenance": research.provenance(),
        "survey": research.survey_means()})


@instructor_required
def research_export(request, kind):
    if not request.user.is_staff:
        raise Http404()
    return _csv_response(kind, None, f"phishguard-{kind}.csv")


def _csv_response(kind, cohort, filename):
    makers = {"submissions": research.export_submissions, "knowledge": research.export_knowledge,
              "survey": research.export_survey}
    if kind not in makers:
        raise Http404()
    resp = HttpResponse(makers[kind](cohort), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp
