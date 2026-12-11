from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class PolitiqueConfidentialiteTests(TestCase):
    def test_page_est_publique_et_affiche_les_sections_principales(self):
        response = self.client.get(reverse('core:politique_confidentialite'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Politique de confidentialité')
        self.assertContains(response, 'FOSEH Safar')
        self.assertContains(response, 'Données collectées')
        self.assertContains(response, 'Durée de conservation')
        self.assertContains(response, 'Droits des utilisateurs')
        self.assertContains(response, 'service.client@fosehsafar.com')
from django.urls import reverse


class AccueilTests(TestCase):
    def test_accueil_est_public_et_dans_core(self):
        response = self.client.get(reverse('core:accueil'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/accueil.html')
        self.assertContains(response, 'Votre prochain séjour commence ici')
        self.assertNotContains(response, 'Notre sélection')
        self.assertNotContains(response, 'property-card')
        self.assertNotContains(response, 'map-label')
        self.assertNotContains(response, 'openstreetmap.org')
        self.assertContains(response, 'Ouvrir dans Google Maps')

    def test_feuille_de_style_est_trouvee(self):
        self.assertIsNotNone(finders.find('css/site.css'))
        self.assertIsNotNone(finders.find('accounts/auth.css'))


class AccueilResidenceTests(TestCase):
    def test_accueil_presente_les_logements_sans_prix(self):
        from apartments.models import Appartement
        from core.models import AvisSejour

        Appartement.objects.create(titre='Les Palmiers', description='Balcon', capacite=4)
        for publie, texte in [(True, 'Magnifique balcon'), (False, 'Avis en attente')]:
            AvisSejour.objects.create(signature='Voyageur', texte=texte, note=4,
                                      date_sejour='2026-01-01', publie=publie)
        response = self.client.get(reverse('core:accueil'))
        self.assertContains(response, 'Les Palmiers')
        self.assertNotContains(response, 'MAD')
        self.assertContains(response, 'Organiser votre arrivée')
        self.assertNotContains(response, 'newsletter')
        self.assertContains(response, 'Magnifique balcon')
        self.assertNotContains(response, 'Avis en attente')
        self.assertContains(response, 'class="gallery-open"', count=6)

    def test_filtre_voyageurs_depuis_accueil(self):
        from datetime import timedelta

        from django.utils.timezone import localdate
        from apartments.models import Appartement

        for capacite in (2, 4):
            Appartement.objects.create(titre=f'Séjour {capacite}', capacite=capacite)
        debut = localdate() + timedelta(days=30)
        if debut.month == 8 or (debut + timedelta(days=1)).month == 8:
            debut += timedelta(days=32)
        response = self.client.get(reverse('apartments:liste'), {
            'date_debut': debut, 'date_fin': debut + timedelta(days=1), 'voyageurs': 3,
        })
        self.assertEqual([logement.capacite for logement in response.context['page_obj']], [4])
