"""Tests de l'API : droits par rôle, circuit de validation, import PDF, intentions."""
from datetime import timedelta
import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role, User
from content import models as m
from interactions.models import ContactRequest, PrayerIntention

DOSSIER_PDF = Path(__file__).resolve().parents[2] / 'Site_paroissial_Saint_Augustin_Ngousso_Dossier_de_contenus-1.pdf'


def client_for(role=None, email=None):
    client = APIClient()
    if role:
        user = User.objects.create(username=email or f'{role}@test.cm', email=email or f'{role}@test.cm', role=role)
        client.force_authenticate(user)
        client.user = user
    return client


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix='paroisse-test-media-'), REST_FRAMEWORK={
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework_simplejwt.authentication.JWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.AllowAny'],
    'DEFAULT_THROTTLE_RATES': {'public_submit': '1000/hour', 'auth': '1000/hour'},
})
class ApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_content', photos_dir='/nonexistent', verbosity=0)

    def setUp(self):
        self.visitor = client_for()
        self.paroissien = client_for(Role.PAROISSIEN)
        self.secretariat = client_for(Role.SECRETARIAT)
        self.pretre = client_for(Role.PRETRE)
        self.cure = client_for(Role.CURE)
        self.admin = client_for(Role.ADMIN)

    # --- Lecture publique -------------------------------------------------------
    def test_site_payload_is_public_and_complete(self):
        data = self.visitor.get('/api/site/').json()
        self.assertEqual(data['parish']['slogan'], 'Chrétien ! Je prie et je travaille.')
        self.assertEqual(len(data['schedules']['sunday']), 5)
        self.assertEqual(len(data['events']), 22)
        saint_marc = next(s for s in data['cevSectors'] if s['id'] == 'st-marc')
        self.assertEqual(len(saint_marc['cevs']), 12)
        self.assertEqual(sum(len(p['items']) for p in data['associationPlatforms']), 29)
        self.assertEqual(len(data['youthGroups']['items']), 6)

    def test_visitor_and_paroissien_cannot_write(self):
        for client in (self.visitor, self.paroissien):
            self.assertIn(client.post('/api/news/', {'title': 'x', 'text': 'y'}).status_code, (401, 403))
            self.assertIn(client.patch('/api/settings/', {'phone': '1'}).status_code, (401, 403))
            self.assertIn(client.delete(f'/api/events/{m.Event.objects.first().id}/').status_code, (401, 403))

    def test_drafts_are_hidden_from_public(self):
        m.News.objects.create(title='Brouillon secret', text='...', status=m.Status.DRAFT)
        titles = [n['title'] for n in self.visitor.get('/api/news/').json()]
        self.assertNotIn('Brouillon secret', titles)
        titles = [n['title'] for n in self.secretariat.get('/api/news/').json()]
        self.assertIn('Brouillon secret', titles)

    # --- Circuit de validation --------------------------------------------------
    def test_secretariat_proposes_priest_validates(self):
        res = self.secretariat.post('/api/news/', {'title': 'Annonce', 'text': 'Texte', 'status': 'published'}, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()['status'], 'pending')  # le secrétariat ne publie pas
        news_id = res.json()['id']
        self.assertEqual(self.secretariat.post(f'/api/news/{news_id}/publish/').status_code, 403)
        res = self.pretre.post(f'/api/news/{news_id}/publish/')
        self.assertEqual(res.json()['status'], 'published')
        # Une fois publié, le secrétariat ne peut plus modifier ni supprimer.
        self.assertEqual(self.secretariat.patch(f'/api/news/{news_id}/', {'title': 'X'}, format='json').status_code, 403)
        self.assertEqual(self.secretariat.delete(f'/api/news/{news_id}/').status_code, 403)
        self.assertEqual(self.pretre.patch(f'/api/news/{news_id}/', {'title': 'Corrigé'}, format='json').status_code, 200)
        self.assertEqual(self.pretre.delete(f'/api/news/{news_id}/').status_code, 204)

    def test_priest_publishes_directly(self):
        res = self.pretre.post('/api/events/', {'title': 'Messe', 'date': '2027-01-01'}, format='json')
        self.assertEqual(res.json()['status'], 'published')

    def test_settings_editable_by_secretariat(self):
        res = self.secretariat.patch('/api/settings/', {'phone': '+237 600 00 00 00', 'worship_places': '["A","B"]'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['worship_places'], ['A', 'B'])
        self.assertEqual(self.visitor.get('/api/site/').json()['parish']['phone'], '+237 600 00 00 00')

    # --- Dons : curé uniquement --------------------------------------------------
    def test_donation_accounts_only_cure(self):
        payload = {'kind': 'bank', 'label': 'Compte paroissial', 'account_name': 'Paroisse St Augustin', 'number': '123'}
        self.assertEqual(self.pretre.post('/api/donation-accounts/', payload, format='json').status_code, 403)
        self.assertEqual(self.secretariat.post('/api/donation-accounts/', payload, format='json').status_code, 403)
        res = self.cure.post('/api/donation-accounts/', payload, format='json')
        self.assertEqual(res.status_code, 201)
        accounts = self.visitor.get('/api/site/').json()['donationAccounts']
        self.assertEqual(accounts[0]['accountName'], 'Paroisse St Augustin')

    # --- Utilisateurs et rôles ---------------------------------------------------
    def test_only_cure_manages_roles(self):
        target = self.paroissien.user
        self.assertEqual(self.pretre.get('/api/users/').status_code, 403)
        res = self.cure.patch(f'/api/users/{target.id}/', {'role': 'secretariat'}, format='json')
        self.assertEqual(res.status_code, 200)
        target.refresh_from_db()
        self.assertEqual(target.role, Role.SECRETARIAT)
        # Le curé ne peut pas se retirer son propre rôle.
        res = self.cure.patch(f'/api/users/{self.cure.user.id}/', {'role': 'pretre'}, format='json')
        self.assertEqual(res.status_code, 400)

    @override_settings(DEV_LOGIN_ENABLED=False)
    def test_dev_login_disabled_by_default(self):
        self.assertEqual(self.visitor.post('/api/auth/dev-login/', {'email': 'a@b.cm'}).status_code, 404)

    @override_settings(DEV_LOGIN_ENABLED=True, BOOTSTRAP_ADMIN_EMAILS=['cure@gmail.com'])
    def test_new_user_is_paroissien_and_bootstrap_admin(self):
        res = self.visitor.post('/api/auth/dev-login/', {'email': 'fidele@gmail.com'}, format='json').json()
        self.assertEqual(res['user']['role'], 'paroissien')
        res = self.visitor.post('/api/auth/dev-login/', {'email': 'cure@gmail.com'}, format='json').json()
        self.assertEqual(res['user']['role'], 'admin')
        me = APIClient()
        me.credentials(HTTP_AUTHORIZATION=f"Bearer {res['access']}")
        self.assertEqual(me.get('/api/auth/me/').json()['permissions']['direction'], True)

    # --- Intentions de prière ----------------------------------------------------
    def test_intentions_public_wall_and_moderation(self):
        res = self.visitor.post('/api/intentions/', {'text': 'Pour ma famille', 'category': 'famille', 'is_public': True,
                                                     'author_name': 'Marie'}, format='json')
        self.assertEqual(res.status_code, 201)
        self.visitor.post('/api/intentions/', {'text': 'Privée', 'is_public': False}, format='json')
        wall = self.visitor.get('/api/intentions/').json()
        self.assertEqual([i['text'] for i in wall], ['Pour ma famille'])
        intention_id = wall[0]['id']
        self.assertEqual(self.visitor.post(f'/api/intentions/{intention_id}/pray/').json()['prayed_count'], 1)
        # Les intentions privées ne sont visibles que des prêtres.
        self.assertEqual(len(self.pretre.get('/api/intentions/?scope=all').json()), 2)
        self.assertEqual(len(self.secretariat.get('/api/intentions/?scope=all').json()), 1)
        self.assertEqual(self.secretariat.delete(f'/api/intentions/{intention_id}/').status_code, 403)
        self.assertEqual(self.cure.delete(f'/api/intentions/{intention_id}/').status_code, 204)
        self.assertEqual(self.visitor.get('/api/intentions/').json(), [])

    def test_honeypot_blocks_bots(self):
        res = self.visitor.post('/api/intentions/', {'text': 'spam', 'website': 'http://spam'}, format='json')
        self.assertEqual(res.status_code, 400)

    # --- Demandes reçues -----------------------------------------------------------
    def test_requests_inbox_privacy(self):
        self.visitor.post('/api/requests/', {'kind': 'sacrement', 'name': 'Paul', 'contact': '6', 'message': 'Baptême'}, format='json')
        self.visitor.post('/api/requests/', {'kind': 'pretre', 'name': 'Anne', 'contact': '6', 'message': 'Deuil'}, format='json')
        self.assertEqual(self.visitor.get('/api/requests/').status_code, 401)
        self.assertEqual(len(self.secretariat.get('/api/requests/').json()), 1)  # pas les demandes au prêtre
        self.assertEqual(len(self.pretre.get('/api/requests/').json()), 2)
        req = ContactRequest.objects.get(kind='sacrement')
        res = self.secretariat.patch(f'/api/requests/{req.id}/', {'state': 'done'}, format='json')
        self.assertEqual(res.json()['state'], 'done')

    def test_faith_question_flow(self):
        self.visitor.post('/api/faith-questions/ask/', {'question': 'Pourquoi le Rosaire ?'}, format='json')
        q = m.FaithQuestion.objects.get(question='Pourquoi le Rosaire ?')
        self.assertEqual(q.status, m.Status.PENDING)
        self.pretre.patch(f'/api/faith-questions/{q.id}/', {'answer': 'Parce que…', 'status': 'published'}, format='json')
        faq = self.visitor.get('/api/site/').json()['faithQuestions']
        self.assertIn('Pourquoi le Rosaire ?', [x['q'] for x in faq])

    # --- Import PDF ----------------------------------------------------------------
    def test_pdf_import_updates_agenda(self):
        if not DOSSIER_PDF.exists():
            self.skipTest('PDF du dossier absent')
        m.Event.objects.all().delete()
        upload = SimpleUploadedFile('programme.pdf', DOSSIER_PDF.read_bytes(), content_type='application/pdf')
        res = self.pretre.post('/api/agenda-imports/', {'file': upload}, format='multipart')
        self.assertEqual(res.status_code, 201, res.content)
        rows = res.json()['parsed_rows']
        page6 = [r for r in rows if r['page'] == 6]
        self.assertEqual(len(page6), 22)
        for row in rows:
            row['include'] = row['page'] == 6
        res = self.pretre.post(f"/api/agenda-imports/{res.json()['id']}/apply/", {'rows': rows, 'publish': True}, format='json')
        self.assertEqual(res.json()['created'], 22)
        self.assertEqual(m.Event.objects.filter(status='published').count(), 22)
        # Un second import met à jour au lieu de dupliquer.
        upload = SimpleUploadedFile('programme.pdf', DOSSIER_PDF.read_bytes(), content_type='application/pdf')
        res = self.pretre.post('/api/agenda-imports/', {'file': upload, 'auto_apply': 'true'}, format='multipart')
        # Page 4 : « Messe à la grotte » prolonge un titre existant (mise à jour) ; la prière pour les
        # défunts, formulée autrement aux mêmes dates, est signalée comme doublon possible et ignorée.
        applied = res.json()['applied']
        self.assertEqual((applied['created'], applied['updated'], applied['skipped_duplicates']), (0, 23, 1))
        self.assertEqual(m.Event.objects.count(), 22)

    def test_pdf_import_matches_seeded_agenda(self):
        if not DOSSIER_PDF.exists():
            self.skipTest('PDF du dossier absent')
        upload = SimpleUploadedFile('programme.pdf', DOSSIER_PDF.read_bytes(), content_type='application/pdf')
        res = self.pretre.post('/api/agenda-imports/', {'file': upload, 'auto_apply': 'true'}, format='multipart')
        self.assertEqual(res.json()['applied']['created'], 0)
        self.assertEqual(m.Event.objects.count(), 22)

    def test_pdf_import_forbidden_to_paroissien(self):
        upload = SimpleUploadedFile('x.pdf', b'%PDF-1.4', content_type='application/pdf')
        self.assertEqual(self.paroissien.post('/api/agenda-imports/', {'file': upload}, format='multipart').status_code, 403)

    # --- Rôles : administrateur et curé unique ---------------------------------
    def test_admin_has_same_rights_as_cure(self):
        payload = {'kind': 'bank', 'label': 'Compte', 'number': '1'}
        self.assertEqual(self.admin.post('/api/donation-accounts/', payload, format='json').status_code, 201)
        self.assertEqual(self.admin.get('/api/users/').status_code, 200)

    def test_only_one_cure(self):
        target = self.paroissien.user
        res = self.admin.patch(f'/api/users/{target.id}/', {'role': 'cure'}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('déjà un curé', str(res.json()))
        # Après avoir changé le rôle du curé actuel, le titre peut être transmis.
        fiche = m.Priest.objects.get(slug='landry').id
        res = self.admin.patch(f'/api/users/{self.cure.user.id}/', {'role': 'pretre', 'priest': fiche}, format='json')
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(self.admin.patch(f'/api/users/{target.id}/', {'role': 'cure'}, format='json').status_code, 200)

    def test_admin_cannot_drop_own_rights(self):
        res = self.admin.patch(f'/api/users/{self.admin.user.id}/', {'role': 'pretre'}, format='json')
        self.assertEqual(res.status_code, 400)

    # --- Annonces : fenêtre d'affichage ----------------------------------------
    def test_news_display_window(self):
        from datetime import timedelta
        from django.utils import timezone

        today = timezone.localdate()
        m.News.objects.create(title='Future', text='.', status=m.Status.PUBLISHED, publish_on=today + timedelta(days=2))
        m.News.objects.create(title='Expirée', text='.', status=m.Status.PUBLISHED, expires_on=today - timedelta(days=1))
        m.News.objects.create(title='En cours', text='.', status=m.Status.PUBLISHED, publish_on=today, expires_on=today)
        titles = [n['title'] for n in self.visitor.get('/api/site/').json()['news']]
        self.assertIn('En cours', titles)
        self.assertNotIn('Future', titles)
        self.assertNotIn('Expirée', titles)

    # --- Médias rattachés --------------------------------------------------------
    def test_media_items_for_homily_and_association(self):
        from io import BytesIO
        from PIL import Image

        def image_file(name='photo.jpg'):
            buf = BytesIO()
            Image.new('RGB', (10, 10), 'red').save(buf, 'JPEG')
            return SimpleUploadedFile(name, buf.getvalue(), content_type='image/jpeg')

        homily = self.pretre.post('/api/homilies/', {'title': 'Enseignement', 'date': '2026-11-18'}, format='json').json()
        assoc = m.Association.objects.first()
        # Secrétariat : photos d'une association oui, médias d'un enseignement non.
        res = self.secretariat.post('/api/media-items/', {'association': assoc.id, 'kind': 'image', 'file': image_file()}, format='multipart')
        self.assertEqual(res.status_code, 201, res.content)
        res = self.secretariat.post('/api/media-items/', {'homily': homily['id'], 'kind': 'video', 'url': 'https://youtu.be/abcdefghijk'}, format='json')
        self.assertEqual(res.status_code, 403)
        res = self.pretre.post('/api/media-items/', {'homily': homily['id'], 'kind': 'video', 'url': 'https://youtu.be/abcdefghijk'}, format='json')
        self.assertEqual(res.status_code, 201)
        # Une image .html est refusée.
        bad = SimpleUploadedFile('x.html', b'<script>', content_type='text/html')
        self.assertEqual(self.pretre.post('/api/media-items/', {'homily': homily['id'], 'kind': 'image', 'file': bad}, format='multipart').status_code, 400)
        data = self.visitor.get('/api/site/').json()
        h = next(x for x in data['homilies'] if x['id'] == homily['id'])
        self.assertEqual(h['media'][0]['kind'], 'video')
        a = next(x for p in data['associationPlatforms'] for x in p['associations'] if x['id'] == assoc.id)
        self.assertTrue(a['slug'])
        self.assertEqual(len(a['media']), 1)

    def test_saint_jean_cevs_seeded(self):
        sector = next(x for x in self.visitor.get('/api/site/').json()['cevSectors'] if x['id'] == 'st-jean')
        self.assertEqual(len(sector['cevs']), 8)


    # --- Histoire et traduction ---------------------------------------------------
    def test_history_three_editable_blocks(self):
        history = self.visitor.get('/api/site/').json()['history']
        self.assertEqual(len(history), 3)
        self.assertIn('1988', history[2]['period'] + history[2]['text'])
        chapter_id = history[0]['id']
        self.assertEqual(self.secretariat.patch(f'/api/history/{chapter_id}/', {'title': 'X'}, format='json').status_code, 403)
        res = self.pretre.patch(f'/api/history/{chapter_id}/', {'title': 'Les origines', 'i18n': {'en': {'title': 'The origins'}}}, format='json')
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(self.visitor.get('/api/site/?lang=en').json()['history'][0]['title'], 'The origins')

    def test_english_version_with_french_fallback(self):
        en = self.visitor.get('/api/site/?lang=en').json()
        self.assertEqual(en['lang'], 'en')
        self.assertEqual(en['parish']['slogan'], 'Christian! I pray and I work.')
        # Contenu sans traduction : reste en français.
        self.pretre.post('/api/news/', {'title': 'Annonce sans traduction', 'text': 'Texte'}, format='json')
        titles = [n['title'] for n in self.visitor.get('/api/site/?lang=en').json()['news']]
        self.assertIn('Annonce sans traduction', titles)
        # Langue inconnue : français.
        self.assertEqual(self.visitor.get('/api/site/?lang=de').json()['lang'], 'fr')

    def test_i18n_rejects_unknown_language(self):
        news = m.News.objects.first()
        res = self.pretre.patch(f'/api/news/{news.id}/', {'i18n': {'de': {'title': 'Hallo'}}}, format='json')
        self.assertEqual(res.status_code, 400)

    # --- Prêtres : fiche reliée au compte, droits limités ----------------------
    def test_priest_role_requires_existing_priest_name(self):
        target = self.paroissien.user
        res = self.admin.patch(f'/api/users/{target.id}/', {'role': 'pretre'}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('priest', res.json())
        fiche = m.Priest.objects.get(slug='malik')
        res = self.admin.patch(f'/api/users/{target.id}/', {'role': 'pretre', 'priest': fiche.id}, format='json')
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()['priest_name'], str(fiche))
        fiche.refresh_from_db()
        self.assertEqual(fiche.user, target)
        # La même fiche ne peut pas être donnée à un second compte.
        other = self.secretariat.user
        res = self.cure.patch(f'/api/users/{other.id}/', {'role': 'pretre', 'priest': fiche.id}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('déjà reliée', str(res.json()))
        # Retirer le rôle de prêtre détache la fiche.
        res = self.admin.patch(f'/api/users/{target.id}/', {'role': 'paroissien'}, format='json')
        self.assertEqual(res.status_code, 200)
        fiche.refresh_from_db()
        self.assertIsNone(fiche.user)

    def test_priest_cannot_manage_users_roles_or_priest_list(self):
        target = self.paroissien.user
        self.assertEqual(self.pretre.get('/api/users/').status_code, 403)
        self.assertEqual(self.pretre.patch(f'/api/users/{target.id}/', {'role': 'admin'}, format='json').status_code, 403)
        self.assertEqual(self.pretre.patch(f'/api/users/{self.pretre.user.id}/', {'role': 'admin'}, format='json').status_code, 403)
        fiche = m.Priest.objects.get(slug='malik')
        self.assertEqual(self.pretre.patch(f'/api/priests/{fiche.id}/', {'name': 'X'}, format='json').status_code, 403)
        self.assertEqual(self.pretre.post('/api/priests/', {'slug': 'x', 'name': 'X', 'role': 'Vicaire'}, format='json').status_code, 403)
        self.assertEqual(self.pretre.delete(f'/api/priests/{fiche.id}/').status_code, 403)
        target.refresh_from_db()
        self.assertEqual(target.role, Role.PAROISSIEN)
        # L'administrateur garde la main sur les fiches, mais le lien au compte ne passe pas par là.
        res = self.admin.patch(f'/api/priests/{fiche.id}/', {'role': 'Vicaire paroissial', 'user': target.id}, format='json')
        self.assertEqual(res.status_code, 200, res.content)
        fiche.refresh_from_db()
        self.assertIsNone(fiche.user)

    def test_priest_keeps_editorial_rights(self):
        res = self.pretre.post('/api/news/', {'title': 'Annonce', 'text': 'Texte'}, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()['status'], 'published')

    # --- Enseignements du mercredi : documents PDF -------------------------------
    def test_teaching_accepts_pdf_documents(self):
        res = self.pretre.post('/api/homilies/', {'kind': 'enseignement', 'title': 'La prière', 'date': '2026-12-16'}, format='json')
        self.assertEqual(res.status_code, 201, res.content)
        homily = res.json()['id']
        pdf = SimpleUploadedFile('enseignement.pdf', b'%PDF-1.4\n%%EOF', content_type='application/pdf')
        res = self.pretre.post('/api/media-items/', {'homily': homily, 'kind': 'pdf', 'file': pdf, 'caption': 'Texte'}, format='multipart')
        self.assertEqual(res.status_code, 201, res.content)
        media = self.visitor.get('/api/site/').json()['homilies'][0]['media']
        self.assertEqual(media[0]['kind'], 'pdf')
        self.assertTrue(media[0]['src'].endswith('.pdf'))
        # Mauvais type de fichier, ou PDF déguisé en image : refusés.
        bad = SimpleUploadedFile('notes.mp3', b'x', content_type='audio/mpeg')
        res = self.pretre.post('/api/media-items/', {'homily': homily, 'kind': 'pdf', 'file': bad}, format='multipart')
        self.assertEqual(res.status_code, 400)
        pdf2 = SimpleUploadedFile('a.pdf', b'%PDF-1.4', content_type='application/pdf')
        res = self.pretre.post('/api/media-items/', {'homily': homily, 'kind': 'image', 'file': pdf2}, format='multipart')
        self.assertEqual(res.status_code, 400)
        # Le secrétariat ne touche pas aux enseignements.
        pdf3 = SimpleUploadedFile('b.pdf', b'%PDF-1.4', content_type='application/pdf')
        res = self.secretariat.post('/api/media-items/', {'homily': homily, 'kind': 'pdf', 'file': pdf3}, format='multipart')
        self.assertEqual(res.status_code, 403)


class SitemapTests(TestCase):
    def test_plan_du_site(self):
        today = timezone.localdate()
        publie = m.Homily.objects.create(title='Publié', date=today, status=m.Status.PUBLISHED)
        programme = m.Homily.objects.create(title='Programmé', date=today + timedelta(days=3), status=m.Status.PUBLISHED)
        brouillon = m.Homily.objects.create(title='Brouillon', date=today)
        response = APIClient().get('/api/sitemap.xml')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/xml; charset=utf-8')
        xml = response.content.decode()
        self.assertIn('<loc>http://testserver/messes</loc>', xml)
        self.assertIn(f'/foi/enseignements/{publie.pk}</loc>', xml)
        self.assertNotIn(f'/foi/enseignements/{programme.pk}</loc>', xml)
        self.assertNotIn(f'/foi/enseignements/{brouillon.pk}</loc>', xml)
        self.assertNotIn('/espace', xml)
