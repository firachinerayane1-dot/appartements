from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class AvisSejour(models.Model):
    signature = models.CharField(max_length=80)
    texte = models.TextField()
    note = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    publie = models.BooleanField(default=False, verbose_name="Accord de publication obtenu")
    date_sejour = models.DateField()

    class Meta:
        verbose_name = "avis de séjour"
        verbose_name_plural = "avis de séjour"
        ordering = ['-date_sejour', '-pk']

    def __str__(self):
        return self.signature


class InscriptionNewsletter(models.Model):
    email = models.EmailField(unique=True)
    inscription = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email
