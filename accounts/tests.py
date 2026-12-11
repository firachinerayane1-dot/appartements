from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from .adapters import GoogleAccountAdapter
from .models import Utilisateur


GOOGLE_PROVIDER_SETTINGS = {
    'google': {
        'SCOPE': ['profile', 'email'],
        'AUTH_PARAMS': {'access_type': 'online'},
        'OAUTH_PKCE_ENABLED': True,
        'EMAIL_AUTHENTICATION': True,
        'EMAIL_AUTHENTICATION_AUTO_CONNECT': True,
        'APPS': [{
            'client_id': 'client-google-de-test.apps.googleusercontent.com',
            'secret': 'secret-google-de-test',
            'key': '',
        }],
    },
}


@override_settings(
    GOOGLE_OAUTH_CONFIGURED=True,
    SOCIALACCOUNT_PROVIDERS=GOOGLE_PROVIDER_SETTINGS,
)
class InscriptionTests(TestCase):
    def test_pages_authentification_affichent_google(self):
        connexion = self.client.get(reverse('accounts:connexion'))
        inscription = self.client.get(reverse('accounts:inscription'))
        self.assertContains(connexion, 'Continuer avec Google')
        self.assertContains(inscription, 'S’inscrire avec Google')

    def test_bouton_google_demarre_oauth_et_callback_existe(self):
        response = self.client.post(reverse('google_login'))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].startswith('https://accounts.google.com/'))
        self.assertEqual(
            reverse('google_callback'),
            '/accounts/google/login/callback/',
        )

    def test_connexion_google_conserve_la_destination(self):
        destination = reverse('reservations:mes_reservations')
        response = self.client.get(
            reverse('accounts:connexion'),
            {'next': destination},
        )

        self.assertContains(response, 'name="next"')
        self.assertContains(response, f'value="{destination}"')

    def test_adaptateur_google_remplit_un_nouveau_client(self):
        sociallogin = SocialLogin(
            user=Utilisateur(),
            account=SocialAccount(
                provider='google',
                uid='google-123',
                extra_data={
                    'email': 'client.google@example.com',
                    'given_name': 'Sara',
                    'family_name': 'Amrani',
                },
            ),
        )

        utilisateur = GoogleAccountAdapter().populate_user(
            request=None,
            sociallogin=sociallogin,
            data={'email': 'client.google@example.com'},
        )

        self.assertEqual(utilisateur.email, 'client.google@example.com')
        self.assertEqual(utilisateur.prenom, 'Sara')
        self.assertEqual(utilisateur.nom, 'Amrani')
        self.assertEqual(utilisateur.role, Utilisateur.CLIENT_REGULIER)

    def test_inscription_connecte_le_client(self):
        response = self.client.post(reverse('accounts:inscription'), {
            'role': Utilisateur.CLIENT_REGULIER, 'email': 'nouveau@example.com',
            'nom': 'Nouveau', 'prenom': 'Client', 'telephone': '', 'matricule': '',
            'password1': 'Mot-de-passe-tres-solide-2027', 'password2': 'Mot-de-passe-tres-solide-2027',
            'consentement_donnees': 'on',
        })
        self.assertRedirects(response, reverse('core:accueil'))
        self.assertIn('_auth_user_id', self.client.session)
        self.assertIsNotNone(
            Utilisateur.objects.get(email='nouveau@example.com').consentement_donnees_le
        )

    def test_consentement_aux_politiques_et_aux_donnees_est_obligatoire(self):
        response = self.client.post(reverse('accounts:inscription'), {
            'role': Utilisateur.CLIENT_REGULIER,
            'email': 'sans-consentement@example.com',
            'nom': 'Sans',
            'prenom': 'Consentement',
            'password1': 'Mot-de-passe-tres-solide-2027',
            'password2': 'Mot-de-passe-tres-solide-2027',
        })

        self.assertContains(response, 'Vous devez lire et accepter la politique de confidentialité')
        self.assertFalse(Utilisateur.objects.filter(email='sans-consentement@example.com').exists())

    def test_inscription_affiche_le_lien_vers_la_politique_de_confidentialite(self):
        response = self.client.get(reverse('accounts:inscription'))

        self.assertContains(response, 'J’ai lu et compris la')
        self.assertContains(response, reverse('core:politique_confidentialite'))

    def test_connexion_redirige_vers_next(self):
        utilisateur = Utilisateur.objects.create_user(
            email='client@example.com',
            password='mot-de-passe-solide',
            nom='Client',
            prenom='Test',
        )

        response = self.client.post(
            f"{reverse('accounts:connexion')}?next={reverse('reservations:mes_reservations')}",
            {'username': utilisateur.email, 'password': 'mot-de-passe-solide'},
        )

        self.assertRedirects(response, reverse('reservations:mes_reservations'))

    def test_ajouter_un_matricule_transforme_le_client_en_client_fm6(self):
        utilisateur = Utilisateur.objects.create_user(
            email='profil@example.com',
            password='mot-de-passe-solide',
            nom='Profil',
            prenom='Client',
        )
        self.client.force_login(utilisateur)

        response = self.client.post(reverse('accounts:modifier_profil'), {
            'email': utilisateur.email,
            'nom': utilisateur.nom,
            'prenom': utilisateur.prenom,
            'telephone': '0600000000',
            'matricule': ' FONDATION-123 ',
        })

        self.assertRedirects(response, reverse('accounts:profil'))
        utilisateur.refresh_from_db()
        self.assertEqual(utilisateur.matricule, 'FONDATION-123')
        self.assertEqual(utilisateur.role, Utilisateur.CLIENT_FM6)
        self.assertEqual(utilisateur.get_role_display(), 'Client FM6')

    def test_matricule_obligatoire_pour_client_fm6(self):
        response = self.client.post(reverse('accounts:inscription'), {
            'role': Utilisateur.CLIENT_FM6, 'email': 'fm6@example.com', 'nom': 'FM6', 'prenom': 'Test',
            'password1': 'Mot-de-passe-tres-solide-2027', 'password2': 'Mot-de-passe-tres-solide-2027',
            'consentement_donnees': 'on',
        })
        self.assertContains(response, 'matricule est obligatoire')

    def test_numero_adherent_deja_utilise_est_refuse_sans_creer_de_compte(self):
        Utilisateur.objects.create_user(
            email='fm6-existant@example.com',
            password='mot-de-passe-solide',
            nom='Existant',
            prenom='FM6',
            role=Utilisateur.CLIENT_FM6,
            matricule='FM6-UNIQUE-1',
        )

        response = self.client.post(reverse('accounts:inscription'), {
            'role': Utilisateur.CLIENT_FM6,
            'email': 'fm6-duplicata@example.com',
            'nom': 'Duplicata',
            'prenom': 'FM6',
            'matricule': ' FM6-UNIQUE-1 ',
            'password1': 'Mot-de-passe-tres-solide-2027',
            'password2': 'Mot-de-passe-tres-solide-2027',
            'consentement_donnees': 'on',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ce numéro d&#x27;adhérent est déjà utilisé.")
        self.assertFalse(Utilisateur.objects.filter(email='fm6-duplicata@example.com').exists())

    def test_numero_adherent_inexistant_est_accepte_et_normalise(self):
        response = self.client.post(reverse('accounts:inscription'), {
            'role': Utilisateur.CLIENT_FM6,
            'email': 'fm6-nouveau@example.com',
            'nom': 'Nouveau',
            'prenom': 'FM6',
            'matricule': ' FM6-NOUVEAU-1 ',
            'password1': 'Mot-de-passe-tres-solide-2027',
            'password2': 'Mot-de-passe-tres-solide-2027',
            'consentement_donnees': 'on',
        })

        self.assertRedirects(response, reverse('core:accueil'))
        self.assertEqual(
            Utilisateur.objects.get(email='fm6-nouveau@example.com').matricule,
            'FM6-NOUVEAU-1',
        )

    def test_base_de_donnees_impose_l_unicite_du_numero_adherent(self):
        Utilisateur.objects.create_user(
            email='premier@example.com', password='mot-de-passe', nom='Premier', prenom='FM6',
            role=Utilisateur.CLIENT_FM6, matricule='FM6-DB-1',
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Utilisateur.objects.create_user(
                email='second@example.com', password='mot-de-passe', nom='Second', prenom='FM6',
                role=Utilisateur.CLIENT_FM6, matricule='FM6-DB-1',
            )


class RepriseReservationTests(TestCase):
    def setUp(self):
        from apartments.models import Appartement
        self.user = Utilisateur.objects.create_user(
            email='reprise@example.com', password='mot-de-passe-solide', nom='Test', prenom='Client',
        )
        self.appartement = Appartement.objects.create(
            titre='Studio', description='Test', prix_par_nuit=700, prix_fm6_par_nuit=500, capacite=2,
        )
        self.destination = reverse('reservations:reserver', args=[self.appartement.pk]) + '?date_debut=2027-06-10&date_fin=2027-06-12'

    def test_connexion_retrouve_appartement_et_dates(self):
        response = self.client.get(self.destination)
        login_url = response['Location']
        page = self.client.get(login_url)
        self.assertEqual(page.context['next'], self.destination)
        response = self.client.post(login_url, {
            'username': self.user.email, 'password': 'mot-de-passe-solide',
            'next': self.destination,
        }, follow=True)
        self.assertEqual(response.context['appartement'], self.appartement)
        self.assertEqual(response.context['date_debut'], '2027-06-10')
        self.assertEqual(response.context['date_fin'], '2027-06-12')

    def test_inscription_conserve_destination(self):
        response = self.client.post(reverse('accounts:inscription'), {
            'role': Utilisateur.CLIENT_REGULIER, 'email': 'nouveau-reprise@example.com',
            'nom': 'Nouveau', 'prenom': 'Client', 'password1': 'Mot-de-passe-tres-solide-2027',
            'password2': 'Mot-de-passe-tres-solide-2027', 'consentement_donnees': 'on',
            'next': self.destination,
        })
        self.assertRedirects(response, self.destination)

    def test_destination_externe_refusee(self):
        for destination in ['https://evil.example/', '//evil.example/', 'javascript:alert(1)']:
            with self.subTest(destination=destination):
                self.client.logout()
                response = self.client.post(reverse('accounts:connexion'), {
                    'username': self.user.email, 'password': 'mot-de-passe-solide', 'next': destination,
                })
                self.assertRedirects(response, reverse('core:accueil'))

    def test_nouveau_compte_google_propose_matricule_avant_reservation(self):
        from unittest.mock import patch
        from django.test import RequestFactory
        from urllib.parse import parse_qs, urlsplit
        sociallogin = SocialLogin(user=self.user, account=SocialAccount(provider='google', uid='new'))
        sociallogin.state = {'next': self.destination}
        request = RequestFactory().get('/')
        with patch('allauth.socialaccount.adapter.DefaultSocialAccountAdapter.save_user', return_value=self.user):
            GoogleAccountAdapter().save_user(request, sociallogin)
        url = sociallogin.get_redirect_url(request)
        self.assertEqual(urlsplit(url).path, reverse('accounts:completer_adherent'))
        self.assertEqual(parse_qs(urlsplit(url).query)['next'], [self.destination])
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertContains(response, 'Êtes-vous adhérent FM6 ?')
        response = self.client.post(url, {'adherent': 'oui', 'telephone': '+212 612345678', 'matricule': ' FM6-REPRISE ', 'next': self.destination}, follow=True)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, Utilisateur.CLIENT_FM6)
        self.assertEqual(self.user.matricule, 'FM6-REPRISE')
        self.assertEqual(self.user.telephone, '+212 612345678')
        self.assertEqual(response.context['date_debut'], '2027-06-10')
        self.assertEqual(response.context['tarif_nuit'], 500)

    def test_google_peut_continuer_comme_client_regulier(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('accounts:completer_adherent'), {'adherent': 'non', 'telephone': '0612345678', 'matricule': 'IGNORE', 'next': self.destination})
        self.assertRedirects(response, self.destination)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, Utilisateur.CLIENT_REGULIER)
        self.assertIsNone(self.user.matricule)
        self.assertEqual(self.user.telephone, '0612345678')

    def test_coordonnees_google_obligatoires_selon_le_statut(self):
        self.client.force_login(self.user)
        for donnees, champs in [
            ({'telephone': '0612345678'}, {'adherent'}),
            ({'adherent': 'oui'}, {'telephone', 'matricule'}),
            ({'adherent': 'non'}, {'telephone'}),
            ({'adherent': 'non', 'telephone': 'invalide'}, {'telephone'}),
        ]:
            with self.subTest(donnees=donnees):
                response = self.client.post(reverse('accounts:completer_adherent'), donnees)
                self.assertEqual(set(response.context['form'].errors), champs)

    def test_matricule_deja_utilise_conserve_destination(self):
        Utilisateur.objects.create_user(email='autre@example.com', nom='Autre', prenom='Client', matricule='EXISTANT', role=Utilisateur.CLIENT_FM6)
        self.client.force_login(self.user)
        response = self.client.post(reverse('accounts:completer_adherent'), {'adherent': 'oui', 'telephone': '0612345678', 'matricule': 'EXISTANT', 'next': self.destination})
        self.assertEqual(response.status_code, 200)
        self.assertIn('matricule', response.context['form'].errors)
        self.assertEqual(response.context['next'], self.destination)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, Utilisateur.CLIENT_REGULIER)

    @override_settings(SOCIALACCOUNT_PROVIDERS=GOOGLE_PROVIDER_SETTINGS)
    def test_inscription_allauth_reelle_passe_par_le_matricule(self):
        from allauth.account.models import EmailAddress
        from allauth.core.context import request_context
        from allauth.socialaccount.internal.flows.signup import process_signup
        from urllib.parse import parse_qs, urlsplit
        request = self.client.get(reverse('accounts:connexion')).wsgi_request
        sociallogin = SocialLogin(
            user=Utilisateur(email='nouveau-google@example.com', nom='Google', prenom='Client'),
            account=SocialAccount(provider='google', uid='google-integration'),
            email_addresses=[EmailAddress(email='nouveau-google@example.com', verified=True, primary=True)],
        )
        sociallogin.state = {'next': self.destination}
        with request_context(request):
            response = process_signup(request, sociallogin)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(urlsplit(response['Location']).path, reverse('accounts:completer_adherent'))
        self.assertEqual(parse_qs(urlsplit(response['Location']).query)['next'], [self.destination])
        self.assertTrue(SocialAccount.objects.filter(uid='google-integration').exists())
        self.assertIn('_auth_user_id', request.session)
