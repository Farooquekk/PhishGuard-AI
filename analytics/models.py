import secrets
import string

from django.contrib.auth.models import User
from django.db import models

ALPHABET = string.ascii_uppercase + string.digits


def new_code():
    from .models import Cohort
    while True:
        code = "".join(secrets.choice(ALPHABET.replace("O", "").replace("0", "").replace("I", "").replace("1", ""))
                       for _ in range(6))
        if not Cohort.objects.filter(code=code).exists():
            return code


class Cohort(models.Model):
    """A class or team. Members join with the code; the owning instructor sees their progress."""

    name = models.CharField(max_length=80)
    code = models.CharField(max_length=12, unique=True, default=new_code)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="cohorts")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.code})"
