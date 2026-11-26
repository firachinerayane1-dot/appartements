from .cache import appartement_detail
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Prefetch
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.mixins import administrateur_required
from services.reservation_services import chercher_appartements_disponibles
from .forms import AppartementForm, PeriodeVacancesForm, PhotoForm, RechercheDisponibiliteForm
from .models import Appartement, PeriodeVacances, Photo


def liste(request):
    if request.user.is_authenticated and request.user.est_administrateur():
        return redirect('apartments:admin_liste')

    form = RechercheDisponibiliteForm(request.GET or None)
    appartements = Appartement.objects.none()
    dates_recherche = None
    if form.is_valid():
        debut, fin = form.cleaned_data['date_debut'], form.cleaned_data['date_fin']
        appartements = chercher_appartements_disponibles(debut, fin, request.user)
        if form.cleaned_data['voyageurs']:
            appartements = appartements.filter(capacite__gte=form.cleaned_data['voyageurs'])
        dates_recherche = {'date_debut': debut, 'date_fin': fin}

    photos_cartes = Photo.objects.order_by('-principale', 'pk')[:3]
    appartements = appartements.prefetch_related(
        Prefetch('photos', queryset=photos_cartes, to_attr='photos_carte')
    )
    page = Paginator(appartements, 12).get_page(request.GET.get('page'))
    for appartement in page.object_list:
        appartement.tarif_affiche = appartement.tarif_pour_client(request.user)
        if dates_recherche:
            appartement.nombre_nuits = (fin - debut).days
            appartement.total_sejour = appartement.calculer_prix(debut, fin, request.user)
    return render(
        request,
        'apartments/liste.html',
        {
            'form': form,
            'page_obj': page,
            'dates_recherche': dates_recherche,
        },
    )


def detail(request, pk):
    dates_recherche = None
    est_administrateur = request.user.is_authenticated and request.user.est_administrateur()

    if not est_administrateur:
        form = RechercheDisponibiliteForm(request.GET or None)
        if not form.is_valid():
            messages.info(
                request,
                "Sélectionnez d'abord vos dates d'arrivée et de départ pour consulter un appartement.",
            )
            return redirect('core:accueil')

        debut, fin = form.cleaned_data['date_debut'], form.cleaned_data['date_fin']
        if not chercher_appartements_disponibles(debut, fin, request.user).filter(pk=pk).exists():
            messages.warning(request, "Cet appartement n'est pas disponible pour les dates sélectionnées.")
            return redirect(
                f"{reverse('apartments:liste')}?date_debut={debut:%Y-%m-%d}&date_fin={fin:%Y-%m-%d}"
            )
        dates_recherche = {'date_debut': debut, 'date_fin': fin}

    appartement = appartement_detail(pk)
    nombre_nuits = (dates_recherche['date_fin'] - dates_recherche['date_debut']).days if dates_recherche else None
    total_sejour = (
        appartement.calculer_prix(
            dates_recherche['date_debut'], dates_recherche['date_fin'], request.user
        )
        if dates_recherche else None
    )
    return render(
        request,
        'apartments/detail.html',
        {
            'appartement': appartement,
            'dates_recherche': dates_recherche,
            'tarif_nuit': appartement.tarif_pour_client(request.user),
            'nombre_nuits': nombre_nuits,
            'total_sejour': total_sejour,
        },
    )


@administrateur_required
def admin_liste(request):
    photos = Photo.objects.order_by('-principale', 'pk')[:1]
    appartements = Appartement.objects.prefetch_related(
        Prefetch('photos', queryset=photos, to_attr='photos_admin')
    )
    page = Paginator(appartements, 20).get_page(request.GET.get('page'))
    return render(
        request,
        'apartments/admin_liste.html',
        {'appartements': page, 'page_obj': page},
    )


@administrateur_required
def appartement_form(request, pk=None):
    appartement = get_object_or_404(Appartement, pk=pk) if pk else None
    form = AppartementForm(request.POST or None, instance=appartement)
    photo_form = PhotoForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        appartement = form.save()
        if request.FILES and photo_form.is_valid():
            photo = photo_form.save(commit=False)
            photo.appartement = appartement
            photo.save()
        messages.success(request, "Appartement enregistré.")
        return redirect('apartments:admin_liste')
    return render(request, 'apartments/admin_form.html', {'form': form, 'photo_form': photo_form, 'appartement': appartement})


@administrateur_required
@require_POST
def appartement_supprimer(request, pk):
    try:
        get_object_or_404(Appartement, pk=pk).delete()
    except ProtectedError:
        messages.error(request, "Cet appartement possède des réservations et ne peut pas être supprimé.")
    else:
        messages.success(request, "Appartement supprimé.")
    return redirect('apartments:admin_liste')


@administrateur_required
def vacances_liste(request):
    periodes = PeriodeVacances.objects.select_related('appartement')
    page = Paginator(periodes, 20).get_page(request.GET.get('page'))
    return render(request, 'apartments/vacances_liste.html', {'periodes': page, 'page_obj': page})


@administrateur_required
def vacances_form(request, pk=None):
    periode = get_object_or_404(PeriodeVacances, pk=pk) if pk else None
    form = PeriodeVacancesForm(request.POST or None, instance=periode, initial={'appartement': request.GET.get('appartement')})
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Période de vacances enregistrée.")
        return redirect('apartments:vacances_liste')
    return render(request, 'apartments/vacances_form.html', {'form': form, 'periode': periode})


@administrateur_required
@require_POST
def vacances_supprimer(request, pk):
    get_object_or_404(PeriodeVacances, pk=pk).delete()
    messages.success(request, "Période supprimée.")
    return redirect('apartments:vacances_liste')
