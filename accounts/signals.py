def ensure_profile(sender, instance, created, **kwargs):
    """Every user (including superusers made on the command line) gets a profile row."""
    from .models import UserProfile
    UserProfile.objects.get_or_create(user=instance)
