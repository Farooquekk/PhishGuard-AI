from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from questionnaire.models import QuestionnaireResponse
from .generator import build_certificate_pdf
from .models import Certificate
from .services import eligibility, issue_certificate_if_eligible


def _verify_url(cert):
    return f"{settings.SITE_URL}{reverse('certificates:verify', args=[cert.verify_code])}"


@login_required
def status(request):
    info = eligibility(request.user)
    cert = issue_certificate_if_eligible(request.user) if info["eligible"] else getattr(request.user, "certificate", None)
    survey_done = QuestionnaireResponse.objects.filter(user=request.user).exists()
    return render(request, "certificates/status.html", {
        "info": info, "certificate": cert, "survey_done": survey_done,
        "verify_url": _verify_url(cert) if cert else ""})


@login_required
def download(request):
    cert = getattr(request.user, "certificate", None)
    if not cert:
        return redirect("certificates:status")
    if not cert.verify_code:  # certificates issued before verification existed
        import secrets
        cert.verify_code = secrets.token_urlsafe(12)
        cert.save(update_fields=["verify_code"])
    pdf = build_certificate_pdf(request.user.first_name or request.user.username, cert.overall_percent,
                                cert.certificate_number, timezone.localtime(cert.issued_at).strftime("%d %B %Y"),
                                _verify_url(cert))
    return FileResponse(pdf, as_attachment=True, filename=f"PhishGuard-{cert.certificate_number}.pdf",
                        content_type="application/pdf")


def verify(request, code):
    cert = Certificate.objects.select_related("user").filter(verify_code=code).first()
    return render(request, "certificates/verify.html", {"cert": cert}, status=200 if cert else 404)
