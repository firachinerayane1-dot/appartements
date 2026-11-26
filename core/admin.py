from django.contrib import admin

from .models import AvisSejour


@admin.register(AvisSejour)
class AvisSejourAdmin(admin.ModelAdmin):
    list_display = ('signature', 'date_sejour', 'note', 'publie')
    list_filter = ('publie',)
