from django.db import models
from django.contrib.auth.models import AbstractUser

class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('librarian', 'librarian'),
        ('member', 'member '),
    ]
    role = models.CharField(max_length=50, choices=ROLE_CHOICES, default='member', verbose_name="role")
    phone = models.CharField(max_length=15, blank=True, null=True, verbose_name="phone number")

    def __str__(self):
        return f"{self.first_name} {self.last_name}"