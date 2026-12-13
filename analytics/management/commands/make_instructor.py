from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Give a user instructor access (class dashboards and exports for their own cohorts)."

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, **opts):
        try:
            user = User.objects.get(username=opts["username"])
        except User.DoesNotExist:
            raise CommandError(f"No user named {opts['username']}")
        group, _ = Group.objects.get_or_create(name="Instructors")
        user.groups.add(group)
        self.stdout.write(self.style.SUCCESS(f"{user.username} is now an instructor."))
