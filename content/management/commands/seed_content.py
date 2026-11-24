"""Charge le contenu officiel connu (dossier de contenus du 3 novembre 2026).

    python manage.py seed_content                 # remplit une base vide
    python manage.py seed_content --reset         # efface le contenu et recharge
    python manage.py seed_content --photos-dir ../showcase-site/public/photos

Les intentions, demandes et utilisateurs ne sont jamais touchés.
"""
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from content import models as m

PUB = m.Status.PUBLISHED

PRIESTS = [
    ('cure', 'Mgr', 'Engelbert René Fouda Owona', 'Curé', 'Saint Luc',
     'Coordination générale, conseils et commissions ; 10 associations.', True, False, 'Présentation à paraître.'),
    ('malik', 'Abbé', 'Fernand Malik Djouli Adzi', 'Vicaire paroissial', 'Saint Marc',
     'Groupes de jeunes ; 11 associations.', False, False, 'Présentation à paraître.'),
    ('landry', 'Abbé', 'Landry Tsigo', 'Vicaire paroissial', 'Saint Jean', 'Chorales ; 8 associations.', False, False,
     'Présentation à paraître.'),
    ('weekend', 'Abbé', 'Nom à préciser', 'Vicaire de week-end', '',
     'Messes et confessions du week-end (charge à préciser).', False, True,
     'Le nom et la charge précise du vicaire de week-end seront publiés après confirmation.'),
]

MASSES = [('06h15', True, True), ('08h15', True, True), ('09h45', True, True), ('11h00', True, False), ('18h00', True, False)]

APPOINTMENTS = [
    ('confessions', 'Confessions', 'Vendredi', '7h — 8h', 'Église',
     'Le vicaire de week-end vient en appui selon le planning fixé par le curé.'),
    ('enseignement', 'Enseignement du mercredi', 'Mercredi', '', '',
     'Enseignement paroissial chaque mercredi. Heure et lieu à préciser.'),
    ('adoration', 'Adoration', '', '', '', ''),
    ('permanence', 'Permanence du secrétariat et du prêtre', '', '', '',
     'Permanence du secrétariat et du prêtre : horaires à préciser.'),
]

SACRAMENTS = [
    ('bapteme', 'Baptême', 'Demander un baptême', 'À préciser auprès du secrétariat.', 'Liste des pièces à fournir : à publier.',
     'Catéchèse des sacrements, selon le programme pastoral.', 'Calendrier auprès du secrétariat.', 'Secrétariat paroissial'),
    ('communion', 'Première communion', 'Inscrire à la catéchèse', 'À préciser auprès de l’équipe de catéchèse.',
     'Liste des pièces à fournir : à publier.', 'Catéchisme, Compendium et Coutumier.',
     'Inscriptions selon le calendrier de la catéchèse.', 'Catéchistes'),
    ('confirmation', 'Confirmation', 'Demander la confirmation', 'À préciser auprès de l’équipe de catéchèse.',
     'Liste des pièces à fournir : à publier.', 'Parcours de préparation paroissial.', 'Dates communiquées chaque année.',
     'Catéchistes'),
    ('mariage', 'Mariage', 'Préparer un mariage', 'À préciser auprès du secrétariat.', 'Liste des pièces à fournir : à publier.',
     'Sessions de préparation selon le calendrier paroissial.', 'Selon disponibilités des lieux de culte.',
     'Secrétariat et prêtre accompagnateur'),
    ('confession', 'Confession', 'Venir se confesser', 'Tout baptisé qui souhaite se réconcilier.', 'Aucun document.',
     'Examen de conscience.', 'Chaque vendredi de 7h à 8h, à l’église.', 'Un prêtre de la paroisse'),
    ('funerailles', 'Funérailles', 'Préparer des funérailles', 'Dès l’annonce du décès, contactez le secrétariat.',
     'À préciser auprès du secrétariat.', 'Entretien pour la liturgie et l’accompagnement.',
     'Selon le rite et les disponibilités.', 'Secrétariat paroissial'),
]

SECTORS = [
    ('st-luc', 'Saint Luc', 'Mgr Engelbert René Fouda Owona', '',
     'Secteur confié au curé. La liste des CEV, les responsables laïcs et le programme des descentes seront publiés ici.',
     [], []),
    ('st-marc', 'Saint Marc', 'Abbé Fernand Malik Djouli Adzi', 'Maman Eboutou Véronique et M. Roger Meyong',
     'Secteur confié à l’abbé Fernand Malik. Douze CEV, avec un programme de descentes déjà arrêté.',
     [
         ('Saint Jean-Paul II', 'Maman Bikie'),
         ('Saint Laurent et Sainte Monique', 'Yvonne Ntsama, Maman Yossa Charline Wandji, Justine Pom'),
         ('Saint Paul', 'Élise Ahanda, Angèle Ekoumou'),
         ('Saint Augustin et Saint David', 'Cécile Elongou, Octavie Mendo'),
         ('Saint Uriel', 'Valentine Guiegou, Papa Tagno'),
         ('Saint Ignace de Loyola', 'Chantal Essomba'),
         ('Saint Pierre', 'Charles Kono'),
         ('Saint Lazare', 'Paulette Balla, Maman Bé'),
         ('Saint Joseph', 'Maman Christine'),
         ('Sacré-Cœur', 'Maman Sabine Messina'),
         ('Sainte Marthe Robin', 'Maman Hélène'),
         ('Sainte Famille et Saint Jacques', 'M. Etama, Maman Ndo Marguerite'),
     ],
     [
         ('Octobre', 'Prière du Rosaire'),
         ('Lundi 9 novembre 2026', 'Messe à la grotte'),
         ('11 au 26 novembre 2026', 'Prière pour les défunts avec les familles, bénédiction des tombes et Eucharistie, '
                                    'une CEV par jour du lundi au vendredi'),
         ('Toute l’année', 'Enseignements dans les CEV'),
     ]),
    ('st-jean', 'Saint Jean', 'Abbé Landry Tsigo', '',
     'Secteur confié à l’abbé Landry Tsigo. Huit CEV ; le programme des descentes sera publié ici.',
     [
         ('Saint Jean Marie Vianney', 'Mama Crescence'),
         ('Sainte Marie Madeleine', 'Irène Kontchou'),
         ('Sainte Bernadette', 'Mme Ngaline Bernadette'),
         ('Saint Julien', 'Mme Tengo Pauline'),
         ('Saint Michel Archange', 'Papa Abona'),
         ('Saint Vincent de Paul', 'Papa Barnabé'),
         ('Saint Jean Chrysostome', 'Papa Tsoungui'),
         ('Saint Paul', 'Papa Timothée'),
     ], []),
]

PLATFORMS = [
    ('mariale', 'Plateforme mariale', '', [
        'Amis de Notre-Dame de la Miséricorde', 'Couronne de Roses', 'EKOAN Maria', 'Rosaire Vivant de Sainte Philomène',
        'Legion of Mary', 'Ephata de l’Immaculée Conception', 'Cadets of Mary']),
    ('priere', 'Plateforme christocentrique et de prière', '', [
        'Amis du Très Saint Sacrement', 'Sacré-Cœur de Jésus', 'Jésus Ressuscité', 'Miséricorde Divine', 'Divine Mercy',
        'Précieux Sang', 'Parole de Dieu', 'Colonne de Feu', 'Charismatic Group']),
    ('joseph', 'Plateforme Saint Joseph', 'Familles et états de vie', [
        'Saint Joseph', 'Catholic Men Association', 'Catholic Women Association', 'ACF', 'Sainte Monique',
        'Sainte Pulchérie', 'Sainte Famille']),
    ('action', 'Plateforme action et service', '', [
        'Caritas', 'Catéchistes', 'Dames Apostoliques', 'Groupe des lecteurs', 'Servants de messe', 'Cop Monde']),
]
YOUTH = {'Groupe des lecteurs', 'Servants de messe', 'Cadets of Mary', 'Cop Monde', 'Sainte Famille', 'Précieux Sang'}

COUNCILS = [
    ('Conseil pastoral paroissial', 'Aide le curé à promouvoir et coordonner l’activité pastorale (can. 536).'),
    ('Conseil pour les affaires économiques', 'Aide le curé dans l’administration des biens de la paroisse (can. 537).'),
    ('Conseil des jeunes', 'Coordonne les groupes de jeunes et porte leur voix.'),
]
COMMISSIONS = ['Liturgique', 'Associations', 'Restauration', 'Évangélisation', 'Suivi des travaux', 'Catéchèse']
PROPOSED = [
    ('Communication', 'Proposée au curé. Elle serait naturellement chargée du site.'),
    ('Développement intégral', 'Proposée au curé, en lien avec le thème diocésain.'),
]

MUNERA = [
    ('enseigner', 'Enseigner', ['Enseignement du mercredi (heure et lieu à préciser)', 'Catéchisme, Compendium et Coutumier',
                                'Enseignements dans les CEV', 'Formation des responsables']),
    ('sanctifier', 'Sanctifier', ['Communion en état de grâce', 'Confessions le vendredi de 7h à 8h',
                                  'Catéchèse des sacrements', 'Animation liturgique', 'Récollections par métier']),
    ('gouverner', 'Gouverner', ['Renouvellement des bureaux', 'Budget annuel', 'Travaux du presbytère',
                                'Lien avec l’Économat diocésain', 'Recensement des nécessiteux']),
]

PRAYERS = [
    ('Prière du matin', 'Seigneur, je te remets cette journée. Que tes paroles guident mes pas à Ngousso, au travail, à '
                        'l’école et dans ma famille. Amen.'),
    ('Prière du soir', 'Père, je te rends grâce pour ce jour. Pardonne ce qui a manqué. Garde ceux que j’aime et donne-moi '
                       'le repos. Amen.'),
    ('Prière à Saint Augustin', 'Saint Augustin, toi qui as cherché le Seigneur d’un cœur inquiet jusqu’à trouver en Lui '
                                'le repos, prie pour la paroisse de Ngousso. Amen.'),
    ('Je vous salue Marie', 'Je vous salue Marie, pleine de grâce, le Seigneur est avec vous. Vous êtes bénie entre toutes '
                            'les femmes, et Jésus, le fruit de vos entrailles, est béni. Sainte Marie, Mère de Dieu, priez '
                            'pour nous pauvres pécheurs, maintenant et à l’heure de notre mort. Amen.'),
]

FAITH = [
    ('Qui est Jésus ?', 'Jésus est le Fils de Dieu, vrai Dieu et vrai homme. Il est mort et ressuscité pour nous '
                        'réconcilier avec le Père.'),
    ('Qu’est-ce que l’Église ?', 'L’Église est le peuple rassemblé par le Christ : une famille où l’on prie, on se '
                                 'convertit et on sert.'),
    ('Pourquoi les catholiques prient-ils Marie ?', 'Marie n’est pas adorée. On lui demande d’intercéder. Elle conduit '
     'toujours vers son Fils. Le thème diocésain 2026-2027 invite à prier le Rosaire.'),
    ('Qu’est-ce qu’un sacrement ?', 'Un sacrement est un geste visible du Christ qui donne une grâce invisible : baptême, '
     'eucharistie, confirmation, réconciliation, mariage, ordre, onction des malades.'),
    ('Pourquoi se confesser ?', 'Parce que le pardon a un visage. À Saint Augustin de Ngousso, les confessions ont lieu '
                                'chaque vendredi de 7h à 8h, à l’église.'),
    ('Pourquoi aller à la messe ?', 'La messe est le cœur de la semaine : on écoute la Parole, on rend grâce, on reçoit le '
                                    'Christ. La paroisse célèbre à la chapelle et à la petite église.'),
]

NEWS = [
    ('2026-11-08', 'Paroisse', 'Lancement de l’année pastorale 2026-2027', 'jeunes-vue-yaounde.jpg',
     'Toute la paroisse est convoquée pour ouvrir l’année sous le thème « Une paroisse qui prie et travaille », dans le '
     'sillage diocésain du Rosaire et du développement intégral.'),
    ('2026-11-09', 'Saint Marc', 'Messe à la grotte — secteur Saint Marc', '',
     'Lundi 9 novembre, messe à la grotte pour les CEV du secteur Saint Marc.'),
    ('2026-11-11', 'Saint Marc', 'Prière pour les défunts dans les CEV', '',
     'Du 11 au 26 novembre, prière pour les défunts avec les familles, bénédiction des tombes et Eucharistie, une CEV '
     'par jour du lundi au vendredi dans le secteur Saint Marc.'),
    ('2026-11-28', 'Jeunes', 'Journée d’amitié des jeunes « S’amuser avec le Christ »', 'jeunes-tournoi.jpg',
     'Samedi 28 novembre au complexe Mundi. Les groupes de jeunes de la paroisse sont invités.'),
]

EVENTS = [
    ('2026-11-08', None, 'Lancement de l’année pastorale 2026-2027', 'Paroisse', 'Toute la paroisse', 'paroisse'),
    ('2026-11-09', None, 'Messe à la grotte — secteur Saint Marc', 'Grotte', 'Secteur Saint Marc', 'secteur'),
    ('2026-11-11', '2026-11-26', 'Prière pour les défunts et bénédiction des tombes', 'CEV du secteur Saint Marc',
     'Familles du secteur', 'secteur'),
    ('2026-11-28', None, 'Journée d’amitié des jeunes « S’amuser avec le Christ »', 'Complexe Mundi', 'Groupes de jeunes',
     'jeunes'),
] + [
    (d, None, f'Récollection : {t}', 'À préciser', a, 'recollection') for d, t, a in [
        ('2026-12-05', 'fonction publique et administration', 'Fonctionnaires'),
        ('2026-12-12', 'enseignants et personnel de l’éducation', 'Enseignants'),
        ('2027-01-09', 'commerçants et bayam-sellam', 'Commerçants'),
        ('2027-01-23', 'forces de défense et de sécurité', 'Forces de l’ordre'),
        ('2027-02-06', 'personnel de santé', 'Soignants'),
        ('2027-02-20', 'transporteurs', 'Taxis, moto-taxis'),
        ('2027-03-06', 'couture, coiffure, esthétique, ménagères', 'Femmes'),
        ('2027-03-20', 'justice et droit', 'Juristes'),
        ('2027-04-10', 'banques, assurances, microfinance', 'Agents financiers'),
        ('2027-04-24', 'agriculteurs et vendeurs de vivres', 'Agriculteurs'),
        ('2027-05-01', 'ouvriers, gardiens, employés de maison', 'Travailleurs'),
        ('2027-05-22', 'restauration et hôtellerie', 'Restaurateurs'),
        ('2027-06-05', 'bâtiment et artisans', 'Artisans'),
        ('2027-06-19', 'médias, communication, numérique', 'Communicants'),
        ('2027-07-03', 'entrepreneurs et employeurs', 'Chefs d’entreprise'),
        ('2027-07-17', 'étudiants et chercheurs d’emploi', 'Jeunes adultes'),
        ('2027-08-07', 'artistes, musiciens, sportifs', 'Artistes'),
        ('2027-08-14', 'retraités et personnes âgées', 'Aînés'),
    ]
]

PHOTOS = [
    ('jeunes-vue-yaounde.jpg', 'Jeunes en cercle, main dans la main, face à Yaoundé', 'Rassemblement des jeunes, vue sur Yaoundé', 'Jeunes', True),
    ('jeunes-tournoi.jpg', 'Groupe de jeunes sur un terrain, autour d’un trophée', 'Journée sportive des jeunes', 'Jeunes', False),
    ('jeunes-coeur.jpg', 'Mains des jeunes formant un cœur sous le ciel', 'Les jeunes de Saint Augustin', 'Jeunes', False),
    ('enfants-cercle-colline.jpg', 'Enfants et jeunes en cercle sur une colline', 'Sortie des enfants — cercle de fraternité', 'Enfants', False),
    ('enfants-sortie-colline.jpg', 'Groupe d’enfants et d’accompagnateurs sur la colline', 'Sortie des enfants', 'Enfants', False),
    ('enfants-visite-crtv.jpg', 'Enfants de la paroisse en visite à CRTV', 'Visite des enfants à CRTV', 'Enfants', False),
]

CONTENT_MODELS = [
    m.Munus, m.Priest, m.MassTime, m.Appointment, m.Sacrament, m.Descent, m.Cev, m.Sector, m.Association, m.Platform,
    m.Choir, m.Council, m.Commission, m.Prayer, m.HistoryChapter, m.FaithQuestion, m.News, m.Event, m.Photo, m.Download, m.Project,
]


class Command(BaseCommand):
    help = 'Charge le contenu officiel connu du site paroissial.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Efface le contenu éditorial avant de recharger.')
        parser.add_argument('--photos-dir', default=str(Path(settings.BASE_DIR).parent / 'showcase-site' / 'public' / 'photos'))

    @transaction.atomic
    def handle(self, *args, reset=False, photos_dir=None, **options):
        if reset:
            for model in CONTENT_MODELS:
                model.objects.all().delete()
        elif m.Priest.objects.exists():
            self.stdout.write(self.style.WARNING('Contenu déjà présent : rien à faire (utilisez --reset pour recharger).'))
            return

        p = m.ParishSettings.load()
        p.name, p.full_name, p.place = 'Paroisse Saint Augustin', 'Paroisse Saint Augustin de Ngousso', 'Ngousso, Yaoundé'
        p.diocese, p.zone = 'Archidiocèse de Yaoundé', 'Zone pastorale de l’Omnisport'
        p.worship_places = ['La chapelle', 'La petite église']
        p.theme_diocesan = 'Le Rosaire et le développement intégral'
        p.theme_parish = 'Une paroisse qui prie et travaille'
        p.slogan = 'Chrétien ! Je prie et je travaille.'
        p.year_label = 'Année pastorale 2026-2027'
        p.launch_date = date(2026, 11, 8)
        p.objective = 'Nourrir l’engagement pastoral, social et économique des fidèles par la prière.'
        p.address = 'Ngousso, Yaoundé, Cameroun'
        p.landmark = 'Ngousso, Yaoundé — localisation précise à confirmer'
        p.maps_query = 'Ngousso Yaoundé Cameroun'
        p.transport = 'Taxi ou moto-taxi vers Ngousso. Le repère d’accès exact sera publié avec l’adresse officielle.'
        p.youth_chaplain = 'Abbé Fernand Malik Djouli Adzi'
        p.choirs_chaplain = 'Abbé Landry Tsigo'
        p.choirs_note = ('Toutes les chorales sont suivies par l’abbé Landry Tsigo. La liste nominative et les messes '
                         'd’animation seront publiées ici.')
        p.donations_intro = ('Offrandes de messe, dons et soutien aux travaux du presbytère. Les coordonnées de paiement ne '
                             'sont publiées qu’après validation du conseil pour les affaires économiques.')
        p.save()

        for i, (slug, title, items) in enumerate(MUNERA):
            m.Munus.objects.create(slug=slug, title=title, items=items, order=i)
        for i, (slug, title, name, role, sector, chap, write_to, pending, bio) in enumerate(PRIESTS):
            m.Priest.objects.create(slug=slug, title=title, name=name, role=role, sector=sector, chaplaincy=chap,
                                    write_to=write_to, pending=pending, bio=bio, order=i)
        for i, (time, chap, pe) in enumerate(MASSES):
            m.MassTime.objects.create(day=m.MassTime.Day.SUNDAY, time=time, chapelle=chap, petite_eglise=pe, order=i)
        for i, (slug, title, days, hours, place, extra) in enumerate(APPOINTMENTS):
            m.Appointment.objects.create(slug=slug, title=title, days=days, hours=hours, place=place, extra=extra, order=i)
        for i, row in enumerate(SACRAMENTS):
            slug, title, action, cond, docs, prep, cal, contact = row
            m.Sacrament.objects.create(slug=slug, title=title, action=action, conditions=cond, documents=docs,
                                       preparation=prep, calendar=cal, contact=contact, order=i)
        for i, (slug, saint, chaplain, lay, blurb, cevs, descents) in enumerate(SECTORS):
            sector = m.Sector.objects.create(slug=slug, saint=saint, chaplain=chaplain, lay_leaders=lay, blurb=blurb, order=i)
            for j, (name, lead) in enumerate(cevs):
                m.Cev.objects.create(sector=sector, name=name, lead=lead, order=j)
            for j, (period, activity) in enumerate(descents):
                m.Descent.objects.create(sector=sector, period=period, activity=activity, order=j)
        for i, (slug, name, subtitle, items) in enumerate(PLATFORMS):
            platform = m.Platform.objects.create(slug=slug, name=name, subtitle=subtitle, order=i)
            for j, item in enumerate(items):
                m.Association.objects.create(platform=platform, name=item, is_youth=item in YOUTH, order=j)
        for i, (name, role) in enumerate(COUNCILS):
            m.Council.objects.create(name=name, role=role, order=i)
        for i, name in enumerate(COMMISSIONS):
            m.Commission.objects.create(name=name, order=i)
        for i, (name, note) in enumerate(PROPOSED):
            m.Commission.objects.create(name=name, note=note, proposed=True, order=100 + i)
        for i, (title, body) in enumerate(PRAYERS):
            m.Prayer.objects.create(title=title, body=body, order=i)
        for i, (q, a) in enumerate(FAITH):
            m.FaithQuestion.objects.create(question=q, answer=a, status=PUB, order=i)
        m.Project.objects.create(title='Travaux du presbytère', progress=0,
                                 text='Projet inscrit au programme pastoral 2026-2027. Modalités de soutien à préciser.')
        m.Download.objects.create(title='Annonces de la semaine', type_label='À paraître', status=PUB)
        for d, d_end, title, place, audience, category in EVENTS:
            m.Event.objects.create(date=d, date_end=d_end, title=title, place=place, audience=audience,
                                   category=category, status=PUB)

        photos = Path(photos_dir) if photos_dir else None
        news_images = {}
        for i, (filename, alt, caption, category, hero) in enumerate(PHOTOS):
            source = photos / filename if photos else None
            if not source or not source.exists():
                continue
            photo = m.Photo(alt=alt, caption=caption, category=category, is_hero=hero, order=i, status=PUB)
            with source.open('rb') as fh:
                photo.image.save(filename, File(fh), save=False)
            photo.save()
            news_images[filename] = photo.image
        for d, category, title, image, text in NEWS:
            news = m.News(date=d, category=category, title=title, text=text, status=PUB)
            if image and image in news_images:
                with news_images[image].open('rb') as fh:
                    news.image.save(image, File(fh), save=False)
            news.save()

        if not m.HistoryChapter.objects.exists():
            from content.history_text import CHAPTERS, CHAPTERS_EN

            for order, (fr, en) in enumerate(zip(CHAPTERS, CHAPTERS_EN)):
                m.HistoryChapter.objects.create(order=order, i18n={'en': en}, **fr)
        if photos:
            call_command('ensure_defaults', photos_dir=str(photos), verbosity=0)
        call_command('load_translations', verbosity=0)

        self.stdout.write(self.style.SUCCESS(
            f'Contenu chargé : {m.Event.objects.count()} événements, {m.Cev.objects.count()} CEV, '
            f'{m.Association.objects.count()} associations, {m.Photo.objects.count()} photos.'
        ))
