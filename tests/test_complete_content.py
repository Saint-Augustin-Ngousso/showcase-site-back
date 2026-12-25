from django.core.management import call_command
from django.test import TestCase

from content import models as m


class CompleteContentTests(TestCase):
    def setUp(self):
        call_command('seed_content', photos_dir='/nonexistent', verbosity=0)

    def test_remplit_les_vides_sans_ecraser_la_saisie(self):
        a = m.Association.objects.get(name='Sainte Monique')
        a.description = 'Texte saisi par l’équipe.'
        a.save()
        call_command('complete_content', verbosity=0)
        a.refresh_from_db()
        self.assertEqual(a.description, 'Texte saisi par l’équipe.')
        self.assertTrue(a.charism)
        self.assertTrue(m.ParishSettings.load().cure_word)
        self.assertFalse(m.Event.objects.filter(place='À préciser').exists())

    def test_page_de_partage(self):
        call_command('complete_content', verbosity=0)
        h = m.Homily.objects.get()
        self.assertEqual(self.client.get(f'/api/partage/enseignements/{h.pk}/').status_code, 404)  # brouillon
        h.status = m.Status.PUBLISHED
        h.save()
        r = self.client.get(f'/api/partage/enseignements/{h.pk}/')
        self.assertContains(r, 'og:title')
        self.assertContains(r, f'/foi/enseignements/{h.pk}')


class DemandeEnseignementTests(TestCase):
    def test_connexion_obligatoire(self):
        from rest_framework.test import APIClient

        from accounts.models import User

        self.client = APIClient()
        body = {'kind': 'enseignement', 'name': 'x', 'subject': 'Le Rosaire', 'message': 'Le Rosaire'}
        self.assertEqual(self.client.post('/api/requests/', body, format='json').status_code, 401)
        user = User.objects.create(username='marie', email='marie@example.com', first_name='Marie')
        self.client.force_authenticate(user)
        self.assertEqual(self.client.post('/api/requests/', body, format='json').status_code, 201)
