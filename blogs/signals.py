from django.dispatch import receiver
from django.db.models.signals import post_save
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.conf import settings
from .models import Profile

User = get_user_model()

@receiver(post_save, sender=User)
def create_user_profile_and_welcome_email(sender, instance, created, **kwargs):
    if created:
        # create profile
        Profile.objects.create(user=instance)

        # send welcome mail (inline, no template file needed)
        if instance.email:
            subject = "Welcome to our Blog!"
            site_url = getattr(settings, "SITE_DOMAIN", "http://127.0.0.1:8000/")

            message = (
                f"Hi {instance.username},\n\n"
                "Welcome to our Blog — thanks for registering!\n\n"
                f"You can log in at: {site_url}\n\n"
                "Best,\n"
                "Our Blog Team"
            )

            from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "no-reply@example.com")
            send_mail(subject, message, from_email, [instance.email], fail_silently=True)
