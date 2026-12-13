from django.db import migrations


def create_profiles(apps, schema_editor):
    User = apps.get_model("auth", "User")
    UserProfile = apps.get_model("accounts", "UserProfile")
    for user in User.objects.filter(profile__isnull=True):
        UserProfile.objects.create(user=user)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_userprofile_cohort_userprofile_consented_at_and_more"), ("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(create_profiles, migrations.RunPython.noop)]
