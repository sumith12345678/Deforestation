from django.db import models
from django.contrib.auth.models import User


class DeforestationReport(models.Model):
    fk_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    before_image = models.ImageField(upload_to="deforestation/before/")
    after_image = models.ImageField(upload_to="deforestation/after/")
    lost_pixels = models.IntegerField()
    total_pixels = models.IntegerField()
    loss_percentage = models.FloatField()
    area_lost = models.FloatField(help_text="Area lost in square meters")
    carbon_loss = models.FloatField(help_text="Carbon loss in kg CO2")
    explanation = models.TextField()
    disasters = models.JSONField(default=list)
    location = models.CharField(max_length=150,default="Kozhikode",help_text="Location of deforestation")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Deforestation Report {self.id} - {self.loss_percentage}%"
