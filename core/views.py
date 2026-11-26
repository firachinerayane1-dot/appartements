from django.conf import settings
from django.db.models import Count, Max, Prefetch
from django.shortcuts import render

from apartments.models import Appartement, Photo
from .models import AvisSejour
from .page_cache import public_page_cache


@public_page_cache
def accueil(request):
    logements = Appartement.objects.filter(disponible=True)
    statistiques = logements.aggregate(nombre=Count('pk'), capacite=Max('capacite'))
    cartes = logements.prefetch_related(Prefetch(
        'photos', queryset=Photo.objects.order_by('-principale', 'pk')[:1], to_attr='couverture'
    ))[:3]
    return render(request, 'core/accueil.html', {
        'logements': cartes, 'stats': statistiques,
        'avis': AvisSejour.objects.filter(publie=True)[:8],
        'arrivee': settings.RAHAL_STAY_CHECK_IN, 'depart': settings.RAHAL_STAY_CHECK_OUT,
        'reseaux': settings.RESIDENCE_RESEAUX, 'reception': settings.RESIDENCE_RECEPTION,
    })


@public_page_cache
def politique_confidentialite(request):
    return render(request, 'core/politique_confidentialite.html')
