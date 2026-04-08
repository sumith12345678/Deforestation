# detector/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail, send_mass_mail
from django.conf import settings
from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from .models import DeforestationReport

@receiver(post_save, sender=DeforestationReport)
def send_deforestation_notification(sender, instance, created, **kwargs):
    """
    Send email to all users when a new deforestation report is created
    """
    if created:  # Only for new reports, not updates
        # Get all active users
        users = User.objects.filter(is_active=True)
        
        # Prepare email content
        subject = f"🚨 New Deforestation Alert: {instance.loss_percentage:.1f}% Forest Loss"
        
        # Create context for email template
        context = {
            'report': instance,
            'site_url': getattr(settings, 'SITE_URL', 'http://127.0.0.1:8000')
        }
        
        # Render HTML email
        html_message = render_to_string('emails/deforestation_alert.html', context)
        plain_message = strip_tags(html_message)
        
        # Send emails
        for user in users:
            if user.email:  # Only send if user has email
                try:
                    send_mail(
                        subject=subject,
                        message=plain_message,
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[user.email],
                        html_message=html_message,
                        fail_silently=True,  # Don't crash if email fails
                    )
                    print(f"✓ Email sent to {user.email}")
                except Exception as e:
                    print(f"✗ Failed to send email to {user.email}: {str(e)}")