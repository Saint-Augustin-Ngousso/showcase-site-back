from datetime import date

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
        if h.date > date.today():  # programmé : invisible avant sa date
            self.assertEqual(self.client.get(f'/api/partage/enseignements/{h.pk}/').status_code, 404)
        h.date = date.today()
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


class ActivitesMouvementTests(TestCase):
    def test_circuit_activite(self):
        import io

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        from rest_framework.test import APIClient

        from accounts.models import Role, User

        call_command('seed_content', photos_dir='/nonexistent', verbosity=0)
        assoc = m.Association.objects.get(name='Caritas')
        resp = User.objects.create(username='r', email='r@example.com', association=assoc)
        buf = io.BytesIO()
        Image.new('RGB', (10, 10)).save(buf, 'JPEG')
        client = APIClient()
        client.force_authenticate(resp)
        r = client.post('/api/activites/', {'title': 'Distribution', 'text': 'Vivres aux familles.',
                                            'images': [SimpleUploadedFile('a.jpg', buf.getvalue())]}, format='multipart')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()['status'], 'pending')
        gallery = lambda: client.get('/api/site/').json()['gallery']  # noqa: E731
        self.assertFalse([p for p in gallery() if p['category'] == 'Caritas'])

        pretre = User.objects.create(username='p', email='p@example.com', role=Role.PRETRE)
        client.force_authenticate(pretre)
        self.assertEqual(client.post(f"/api/news/{r.json()['id']}/publish/").status_code, 200)
        self.assertTrue([p for p in gallery() if p['category'] == 'Caritas'])
        news = [n for n in client.get('/api/site/').json()['news'] if n['association'] == assoc.slug]
        self.assertEqual(len(news[0]['photos']), 1)

        autre = User.objects.create(username='x', email='x@example.com')
        client.force_authenticate(autre)
        self.assertEqual(client.post('/api/activites/', {'title': 't', 'text': 't'}, format='multipart').status_code, 403)
