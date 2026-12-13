from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "accounts"

    def ready(self):
        from django.contrib.auth.models import User
        from django.db.models.signals import post_save

        from .signals import ensure_profile
        post_save.connect(ensure_profile, sender=User, dispatch_uid="pg_ensure_profile")
