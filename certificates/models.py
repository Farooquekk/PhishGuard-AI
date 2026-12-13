from django.db import models
from django.contrib.auth.models import User


class Certificate(models.Model):
    """
    Issued once a user has a graded submission in all 5 required attack
    types. overall_percent is the average score_percent across their best
    submission per type - stored at issue time so the certificate number
    stays meaningful even if later attempts change their live average.
    """

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="certificate")
    overall_percent = models.FloatField()
    certificate_number = models.CharField(max_length=32, unique=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    pdf_file = models.FileField(upload_to="certificates/", blank=True, null=True)  # legacy; PDFs are rendered on demand
    verify_code = models.CharField(max_length=24, unique=True, null=True, blank=True)

    def __str__(self):
        return f"Certificate {self.certificate_number} - {self.user.username} ({self.overall_percent}%)"
