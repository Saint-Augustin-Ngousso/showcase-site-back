"""Complète les textes encore vides ou marqués « à préciser » (décembre 2026).

    python manage.py complete_content

Un champ n'est rempli que s'il est vide ou s'il contient encore le texte provisoire
d'origine : ce que l'équipe a saisi dans l'administration n'est jamais écrasé.
Les fiches des prêtres, les numéros de dons, les téléphones, les responsables et les
jours de réunion ne sont pas touchés : seule la paroisse peut les donner.
"""
from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from content import models as m

CURE_WORD = (
    "La paix du Christ soit avec vous !\n\n"
    "À travers cette plateforme numérique, la paroisse Saint-Augustin de Ngousso franchit une nouvelle étape pour "
    "demeurer proche de tous ses enfants. Portés par notre devise de l’année, « Chrétien ! Je prie et je travaille. », "
    "nous mettons cet outil au service de l’Évangile, de l’organisation de nos communautés et du rayonnement de notre "
    "foi au cœur de Yaoundé.\n\n"
    "Que votre visite ici vous rapproche toujours davantage de l’autel du Seigneur et de la vie fraternelle."
)
CURE_WORD_EN = (
    "The peace of Christ be with you!\n\n"
    "Through this online platform, the parish of Saint Augustine of Ngousso takes a new step to stay close to all its "
    "children. Guided by our motto for the year, “Christian! I pray and I work.”, we place this tool at the service of "
    "the Gospel, of the organisation of our communities and of the witness of our faith in the heart of Yaoundé.\n\n"
    "May your visit here always bring you closer to the altar of the Lord and to fraternal life."
)

RECOLLECTION_PLACE = ('Paroisse Saint-Augustin de Ngousso', 'Saint Augustine Parish, Ngousso')

# (nom, saint patron, résumé, présentation, charisme, missions)
ASSOCIATIONS = {
    'Couronne de Roses': (
        'Vierge Marie',
        'Groupe marial qui offre chaque jour à la Vierge Marie une couronne de prières : le chapelet médité.',
        'La Couronne de Roses rassemble des fidèles qui prient le chapelet ensemble et le méditent. Chaque « Je vous '
        'salue Marie » est comme une rose offerte à la Mère de Dieu. Les membres confient à Marie les intentions de la '
        'paroisse, des familles et des malades, et apprennent avec elle à contempler la vie de Jésus.',
        'La prière mariale simple et fidèle, la contemplation des mystères du Christ avec Marie.',
        'Prier chaque jour le chapelet ; animer la prière mariale en paroisse, surtout en mai et en octobre ; porter '
        'dans la prière les intentions confiées par les fidèles ; visiter et soutenir les membres malades.',
    ),
    'Rosaire Vivant de Sainte Philomène': (
        'Sainte Philomène',
        'Chaîne de prière fondée sur le modèle de Pauline Jaricot : chaque membre prie une dizaine par jour, et '
        'ensemble le groupe offre le Rosaire entier.',
        'Le Rosaire Vivant est né à Lyon en 1826, à l’initiative de la vénérable Pauline Jaricot. Chaque membre médite '
        'chaque jour un mystère du Rosaire en priant une dizaine ; réunis, les membres forment un Rosaire complet, '
        '« vivant ». Pauline Jaricot avait confié l’œuvre à sainte Philomène, dont le groupe porte le nom.',
        'La prière en chaîne, humble et quotidienne, au service de la mission de l’Église.',
        'Méditer chaque jour le mystère confié à chacun ; prier pour la conversion des cœurs et pour les missions ; '
        'animer la prière du Rosaire en paroisse ; accueillir et former les nouveaux membres.',
    ),
    'Ephata de l’Immaculée Conception': (
        'Immaculée Conception',
        'Groupe marial placé sous la protection de l’Immaculée Conception, qui demande au Seigneur d’ouvrir les cœurs '
        'à sa Parole.',
        '« Ephata », c’est-à-dire « Ouvre-toi » : c’est la parole de Jésus au sourd-muet (Marc 7, 34). Le groupe prie '
        'avec Marie, la Vierge immaculée, pour que les cœurs s’ouvrent à Dieu et aux frères. Il célèbre avec une '
        'ferveur particulière la solennité du 8 décembre.',
        'L’écoute de la Parole et la pureté du cœur, à l’exemple de Marie immaculée.',
        'Prier le chapelet et méditer la Parole de Dieu ; préparer la fête de l’Immaculée Conception ; prier pour les '
        'malades et ceux qui sont loin de l’Église ; servir la paroisse lors des grandes célébrations.',
    ),
    'Cadets of Mary': (
        'Vierge Marie',
        'Groupe marial d’enfants et de jeunes, d’expression anglaise, qui apprennent à prier et à servir à l’école de '
        'Marie.',
        'Les Cadets of Mary accueillent les enfants et les jeunes qui veulent grandir dans la foi avec la Vierge Marie. '
        'Les rencontres, souvent en anglais, mêlent prière, chants, catéchèse et activités fraternelles. Les jeunes y '
        'apprennent la discipline, le respect et le service de l’Église.',
        'La simplicité, l’obéissance et la disponibilité de Marie, proposées aux plus jeunes.',
        'Former les enfants et les jeunes à la prière mariale ; les préparer à la vie sacramentelle ; les faire '
        'participer à la liturgie et aux fêtes de la paroisse ; cultiver l’amitié et l’entraide entre eux.',
    ),
    'Amis du Très Saint Sacrement': (
        '',
        'Fidèles unis par l’amour de Jésus présent dans l’Eucharistie, qui assurent des temps d’adoration en paroisse.',
        'Les Amis du Très Saint Sacrement croient que Jésus est réellement présent dans l’hostie consacrée. Ils viennent '
        'L’adorer, Le remercier et Lui confier la paroisse. Ils aident chacun à redécouvrir la messe comme le cœur de la '
        'vie chrétienne.',
        'L’adoration eucharistique et la réparation, dans la fidélité à la messe.',
        'Assurer l’adoration du Saint Sacrement aux heures fixées par la paroisse ; prier pour les prêtres et les '
        'vocations ; préparer la Fête-Dieu ; aider les fidèles à vivre la messe avec foi et respect.',
    ),
    'Miséricorde Divine': (
        'Sainte Faustine Kowalska',
        'Mouvement de prière qui fait connaître et vivre la dévotion à Jésus Miséricordieux transmise par sainte '
        'Faustine.',
        'Le groupe prie le chapelet de la Miséricorde et vit l’heure de la Miséricorde, à 15 heures. Il prépare chaque '
        'année le dimanche de la Divine Miséricorde, le deuxième dimanche de Pâques, par une neuvaine. Les membres se '
        'savent pardonnés et veulent pardonner à leur tour : « Jésus, j’ai confiance en toi. »',
        'La confiance en la miséricorde de Dieu et les œuvres de miséricorde envers le prochain.',
        'Prier le chapelet de la Miséricorde ; animer la neuvaine et la fête de la Divine Miséricorde ; encourager la '
        'confession ; visiter les malades, les personnes seules et les familles éprouvées.',
    ),
    'Divine Mercy': (
        'Sainte Faustine Kowalska',
        'Groupe de prière d’expression anglaise consacré à la Divine Miséricorde, selon le message de sainte Faustine.',
        'Divine Mercy réunit les fidèles anglophones autour du message de Jésus Miséricordieux. Les rencontres se font '
        'en anglais : chapelet de la Miséricorde, heure de la Miséricorde à 15 heures, partage de la Parole. Le groupe '
        'prépare avec Miséricorde Divine la fête du deuxième dimanche de Pâques.',
        'La confiance en Dieu qui pardonne : « Jesus, I trust in you. »',
        'Prier le chapelet de la Miséricorde ; accueillir les fidèles anglophones de la paroisse ; animer la neuvaine '
        'de la Divine Miséricorde ; poser des gestes de miséricorde envers les plus fragiles.',
    ),
    'Précieux Sang': (
        '',
        'Groupe de jeunes qui adore le Christ et médite le prix de notre salut : son Sang versé sur la croix.',
        'Le groupe du Précieux Sang fait découvrir aux jeunes la dévotion au Sang du Christ, signe de l’amour qui va '
        'jusqu’au bout. Les rencontres associent chapelet du Précieux Sang, adoration, méditation de la Passion et vie '
        'fraternelle. Le mois de juillet, traditionnellement consacré au Précieux Sang, y est vécu avec ferveur.',
        'La reconnaissance pour le salut reçu et l’offrande de sa vie au Christ.',
        'Prier le chapelet du Précieux Sang ; participer à l’adoration eucharistique ; prier pour la protection des '
        'familles et la conversion des pécheurs ; entraîner d’autres jeunes vers le Christ.',
    ),
    'Colonne de Feu': (
        '',
        'Groupe de prière et d’intercession qui demande au Seigneur de guider la paroisse comme Il guidait son peuple au '
        'désert.',
        'Le nom du groupe vient du livre de l’Exode : le Seigneur marchait devant son peuple dans une colonne de feu pour '
        'l’éclairer la nuit (Exode 13, 21). Les membres se retrouvent pour la louange, l’écoute de la Parole et '
        'l’intercession. Ils portent les demandes de prière des fidèles.',
        'La louange et l’intercession, dans la confiance que Dieu conduit son peuple.',
        'Prier pour la paroisse, ses prêtres et ses familles ; accueillir les intentions de prière ; organiser des '
        'veillées de louange ; soutenir par la prière les malades et les personnes en difficulté.',
    ),
    'Charismatic Group': (
        'Saint-Esprit',
        'Groupe de prière d’expression anglaise du Renouveau charismatique catholique : louange, Parole de Dieu et '
        'ouverture à l’Esprit Saint.',
        'Charismatic Group rassemble les fidèles anglophones qui veulent vivre une relation personnelle avec le Christ '
        'dans la force de l’Esprit Saint. Les rencontres, en anglais, font une large place à la louange, à la lecture de '
        'la Bible, aux témoignages et à la prière les uns pour les autres, dans la communion avec l’Église et ses '
        'pasteurs.',
        'L’accueil des dons de l’Esprit Saint pour l’annonce de l’Évangile et l’édification de l’Église.',
        'Animer des temps de louange et de prière ; accompagner chacun vers une foi vivante ; prier pour les malades ; '
        'participer à l’évangélisation de la paroisse.',
    ),
    'Catholic Men Association': (
        'Saint Joseph',
        'Association des hommes catholiques d’expression anglaise, appelés à témoigner du Christ en famille, au travail '
        'et dans la société.',
        'La Catholic Men Association réunit les hommes qui veulent vivre leur foi de pères, d’époux et de citoyens. '
        'Prière, formation et entraide en sont le cœur. Les membres soutiennent la paroisse par leur présence, leur '
        'travail et leur exemple.',
        'La responsabilité chrétienne de l’homme, à l’exemple de saint Joseph, juste et travailleur.',
        'Former les hommes à la foi et à la doctrine sociale de l’Église ; soutenir les familles ; participer aux '
        'travaux et aux grandes célébrations de la paroisse ; s’entraider dans les joies et les épreuves.',
    ),
    'Catholic Women Association': (
        'Vierge Marie',
        'Association des femmes catholiques d’expression anglaise, engagées dans la prière, la famille et le service de '
        'la paroisse.',
        'La Catholic Women Association rassemble les femmes qui veulent faire grandir leur foi et la transmettre. Les '
        'rencontres, en anglais, associent prière, formation et solidarité. Les membres prennent soin des familles, des '
        'malades et des plus pauvres, et servent la paroisse lors des célébrations.',
        'La foi active de la femme chrétienne, à l’exemple de Marie au service d’Élisabeth.',
        'Prier et se former ensemble ; accompagner les familles et l’éducation chrétienne des enfants ; visiter les '
        'malades et les veuves ; servir la paroisse lors des fêtes et des deuils.',
    ),
    'ACF': (
        'Sainte Famille',
        'Association Chrétienne des Foyers : des couples et des familles qui veulent vivre l’Évangile au cœur de leur '
        'foyer et le faire rayonner autour d’eux.',
        'L’Association Chrétienne des Foyers réunit des couples mariés et leurs familles. Les membres se soutiennent pour '
        'vivre la fidélité, le dialogue dans le couple, l’éducation des enfants et la prière en famille, à la lumière de '
        'la Parole de Dieu et de l’enseignement de l’Église.',
        'La famille chrétienne, « Église domestique », actrice de l’évangélisation.',
        'Accompagner les couples et les familles ; aider à la préparation au mariage ; promouvoir la prière en famille '
        'et l’éducation chrétienne des enfants ; soutenir les foyers en difficulté.',
    ),
    'Sainte Monique': (
        'Sainte Monique',
        'Mères chrétiennes qui prient pour leurs enfants et leurs familles, à l’exemple de sainte Monique, mère de saint '
        'Augustin, patron de notre paroisse.',
        'Sainte Monique a prié et pleuré pendant des années pour la conversion de son fils Augustin, jusqu’à le voir '
        'devenir l’un des plus grands saints de l’Église. Le groupe porte cette même espérance : les mamans s’y '
        'retrouvent pour prier pour leurs enfants, leurs époux et leurs foyers, et pour se soutenir dans leur mission '
        'éducative.',
        'La prière persévérante et l’espérance qui ne se décourage pas.',
        'Prier pour les enfants, surtout ceux qui sont loin de Dieu ; soutenir les mères en difficulté ; transmettre la '
        'foi en famille ; célébrer la fête de sainte Monique le 27 août, veille de la Saint-Augustin.',
    ),
    'Sainte Famille': (
        'Sainte Famille de Nazareth',
        'Groupe de jeunes placé sous la protection de la Sainte Famille de Nazareth : prière, formation humaine et '
        'préparation à une vie de famille chrétienne.',
        'Jésus a grandi à Nazareth auprès de Marie et de Joseph « en sagesse, en taille et en grâce » (Luc 2, 52). Le '
        'groupe Sainte Famille aide les jeunes à grandir de la même manière : dans la prière, dans le respect de leurs '
        'parents, dans l’amitié et dans la préparation de leur avenir.',
        'L’amour, le respect et le travail vécus dans la famille, à l’exemple de Nazareth.',
        'Prier et se former ensemble ; préparer les jeunes à la vie affective et familiale ; servir la paroisse lors des '
        'célébrations ; organiser des activités fraternelles et solidaires.',
    ),
    'Dames Apostoliques': (
        '',
        'Femmes engagées dans l’apostolat et le service de la paroisse : prière, visites et soin de la maison de Dieu.',
        'Les Dames Apostoliques mettent leur temps et leurs talents au service de l’Église. Par la prière, la visite des '
        'malades et des familles éprouvées, et l’aide apportée lors des célébrations, elles rendent visible la charité '
        'du Christ dans la paroisse.',
        'Le service humble et fidèle de l’Église, à l’exemple des saintes femmes de l’Évangile.',
        'Prier pour la paroisse et ses prêtres ; visiter les malades et les personnes seules ; aider à la préparation '
        'des célébrations ; accueillir les nouveaux paroissiens.',
    ),
}

# Textes écrits par erreur le 25/12/2026, corrigés par l'abbé : remplacés s'ils sont encore en place.
OUTDATED = {
    ('ACF', 'summary'): 'Action Catholique des Familles : des foyers chrétiens qui veulent vivre l’Évangile au quotidien et le '
                        'faire rayonner autour d’eux.',
    ('ACF', 'description'): 'L’ACF réunit des couples et des familles qui se soutiennent pour vivre leur mariage et leur vie '
                            'de famille selon l’Évangile. Selon la démarche de l’Action catholique, les membres regardent '
                            'ensemble leur vie, la confrontent à la Parole de Dieu et passent à l’action.',
}

COMMISSION_NOTES = {
    'Restauration': ('Prépare et sert les repas lors des fêtes, des rencontres et des grands rassemblements de la paroisse.',
                     'Prepares and serves meals at parish feasts, meetings and large gatherings.'),
    'Liturgique': ('Prépare et coordonne les célébrations : chorales, lecteurs, servants de messe, décoration et '
                   'calendrier liturgique.',
                   'Prepares and coordinates celebrations: choirs, readers, altar servers, decoration and liturgical '
                   'calendar.'),
    'Associations': ('Accompagne la vie des mouvements : renouvellement des bureaux, respect du coutumier diocésain, '
                     'lien entre les plateformes.',
                     'Supports the life of the groups: renewal of committees, diocesan rules, links between platforms.'),
    'Évangélisation': ('Porte l’Évangile au-delà des murs de l’église : présence dans les CEV, accueil des nouveaux '
                       'paroissiens, missions dans le quartier.',
                       'Takes the Gospel beyond the church walls: presence in the CEVs, welcome of newcomers, '
                       'missions in the neighbourhood.'),
    'Suivi des travaux': ('Suit les chantiers de la paroisse, dont les travaux du presbytère, en lien avec le conseil '
                          'pour les affaires économiques.',
                          'Follows the parish building works, including the presbytery, with the finance council.'),
    'Catéchèse': ('Organise la catéchèse des enfants, des jeunes et des adultes, et la préparation aux sacrements.',
                  'Organises catechesis for children, young people and adults, and preparation for the sacraments.'),
}

TEACHING_TITLE = '« Chrétien ! Je prie et je travaille »'
TEACHING_EXCERPT = ('Notre devise de l’année n’oppose pas la prière et le travail : elle les unit. Prier donne un sens '
                    'au travail, et le travail bien fait devient une prière.')
TEACHING_TEXT = """Notre paroisse a choisi pour cette année pastorale une devise toute simple : « Chrétien ! Je prie et je travaille. » Elle rejoint le thème de notre archidiocèse, le Rosaire et le développement intégral.

1. Je prie

Le chrétien commence par se tenir devant Dieu. « Sans moi, vous ne pouvez rien faire », dit Jésus (Jean 15, 5). La prière n’est pas une fuite hors de la vie : c’est là que nous recevons la force, la lumière et la paix pour la vivre. Le Rosaire, que l’archidiocèse nous invite à redécouvrir, nous fait parcourir avec Marie toute la vie du Christ, de Nazareth à la Résurrection.

2. Je travaille

Dieu a confié la création à l’homme « pour la cultiver et la garder » (Genèse 2, 15). Jésus lui-même a travaillé de ses mains à Nazareth, et saint Paul rappelle : « Si quelqu’un ne veut pas travailler, qu’il ne mange pas non plus » (2 Thessaloniciens 3, 10). Le travail honnête nourrit la famille, construit le pays et rend sa dignité à celui qui l’accomplit. Le commerçant, l’enseignant, le moto-taximan, la ménagère, l’étudiant : chacun sert Dieu à sa place.

3. Les deux ensemble

Saint Augustin, notre patron, a beaucoup réfléchi à l’union de la prière et de l’action. Prier sans travailler, c’est attendre de Dieu ce qu’il nous a donné les moyens de faire. Travailler sans prier, c’est oublier de qui viennent nos forces. Ensemble, la prière et le travail deviennent une offrande : le travail bien fait est déjà une prière.

Pour la semaine

• Commencer chaque journée de travail par une courte prière, et la confier à Dieu le soir.
• Prier au moins une dizaine du chapelet chaque jour, en famille si possible.
• Faire son travail avec honnêteté, même quand personne ne regarde.
• Participer à la récollection prévue pour son corps de métier."""


class Command(BaseCommand):
    help = 'Complète les textes encore vides ou provisoires, sans écraser ce que l’équipe a saisi.'

    def handle(self, *args, **options):
        self.count = 0
        with transaction.atomic():
            self.parish()
            self.schedules()
            self.program()
            self.events()
            self.associations()
            self.misc()
        self.stdout.write(self.style.SUCCESS(f'Contenu complété : {self.count} champ(s).'))

    def fill(self, obj, field, fr, en=None, old=()):
        """Remplit `field` s'il est vide ou encore égal à l'un des textes provisoires `old`."""
        current = getattr(obj, field)
        if current and (current.strip() if isinstance(current, str) else current) not in old:
            return False
        setattr(obj, field, fr)
        if en is not None:
            obj.i18n = dict(obj.i18n or {})
            obj.i18n['en'] = {**obj.i18n.get('en', {}), field: en}
        self.count += 1
        return True

    def parish(self):
        p = m.ParishSettings.load()
        self.fill(p, 'cure_word', CURE_WORD, CURE_WORD_EN)
        self.fill(p, 'weekly_rhythm',
                  ['Mercredi : l’enseignement de la semaine', 'Jeudi : une question sur la foi',
                   'Dimanche : l’homélie'],
                  ['Wednesday: the teaching of the week', 'Thursday: a question about the faith',
                   'Sunday: the homily'])
        self.fill(p, 'landmark', 'Ngousso, Yaoundé', 'Ngousso, Yaoundé',
                  old=('Ngousso, Yaoundé — localisation précise à confirmer',))
        self.fill(p, 'transport', 'En taxi ou en moto-taxi, demandez la paroisse catholique Saint-Augustin de Ngousso.',
                  'By taxi or motorbike taxi, ask for the Catholic parish of Saint Augustine, Ngousso.',
                  old=('Taxi ou moto-taxi vers Ngousso. Le repère d’accès exact sera publié avec l’adresse officielle.',))
        landry = ('Abbé Landry Tigotsap Tonfack', 'Fr Landry Tigotsap Tonfack')
        self.fill(p, 'choirs_chaplain', *landry, old=('Abbé Landry Tsigo',))
        self.fill(p, 'choirs_note', 'Toutes les chorales sont suivies par l’abbé Landry Tigotsap Tonfack.',
                  'All choirs are accompanied by Fr Landry Tigotsap Tonfack.',
                  old=('Toutes les chorales sont suivies par l’abbé Landry Tsigo. La liste nominative et les messes '
                       'd’animation seront publiées ici.',))
        p.save()

    def schedules(self):
        for slug, fields in {
            'enseignement': [
                ('place', 'Église Saint-Augustin', 'Saint Augustine Church', ()),
                ('extra', 'Chaque mercredi à 17h00, un prêtre de la paroisse donne un enseignement sur la Parole de Dieu, '
                          'la foi et la vie chrétienne. Ouvert à tous.',
                 'Every Wednesday at 5 pm, a parish priest gives a teaching on the Word of God, the faith and Christian '
                 'life. Open to all.',
                 ('Enseignement paroissial chaque mercredi. Heure et lieu à préciser.',)),
            ],
            'adoration': [('place', 'Église Saint-Augustin', 'Saint Augustine Church', ('Chapelle',))],
            'permanence': [
                ('extra', 'Pour rencontrer un prêtre, adressez-vous au secrétariat paroissial ou utilisez le formulaire '
                          '« Parler à un prêtre » de ce site.',
                 'To meet a priest, contact the parish office or use the “Talk to a priest” form on this site.',
                 ('Permanence du secrétariat et du prêtre : horaires à préciser.',)),
            ],
        }.items():
            obj = m.Appointment.objects.filter(slug=slug).first()
            if obj:
                for field, fr, en, old in fields:
                    self.fill(obj, field, fr, en, old)
                obj.save()

    def program(self):
        munus = m.Munus.objects.filter(slug='enseigner').first()
        old = 'Enseignement du mercredi (heure et lieu à préciser)'
        if munus and old in munus.items:
            i = munus.items.index(old)
            munus.items[i] = 'Enseignement du mercredi à 17h00'
            en = list((munus.i18n or {}).get('en', {}).get('items') or [])
            if len(en) == len(munus.items):
                en[i] = 'Wednesday teaching at 5 pm'
                munus.i18n['en']['items'] = en
            munus.save()
            self.count += 1
        sector = m.Sector.objects.filter(slug='st-luc').first()
        if sector and sector.cevs.exists():
            self.fill(sector, 'blurb',
                      'Secteur confié au curé, Mgr Engelbert René Fouda Owona. Les CEV du secteur et leurs responsables '
                      'sont présentés ci-dessous.',
                      'Sector entrusted to the parish priest, Mgr Engelbert René Fouda Owona. The CEVs of the sector and '
                      'their leaders are listed below.',
                      old=('Secteur confié au curé. La liste des CEV, les responsables laïcs et le programme des '
                           'descentes seront publiés ici.',))
            sector.save()
        for sector in m.Sector.objects.filter(chaplain='Abbé Landry Tsigo'):
            sector.chaplain = 'Abbé Landry Tigotsap Tonfack'
            sector.save()
            self.count += 1

    def events(self):
        for ev in m.Event.objects.filter(category='recollection'):
            self.fill(ev, 'place', *RECOLLECTION_PLACE, old=('À préciser', 'Église Saint-Augustin de Ngousso'))
            who = (ev.audience or 'les fidèles').lower()
            self.fill(ev, 'description',
                      f'Matinée de prière et de réflexion pour les {who} : enseignement sur la foi au travail, temps de '
                      'confession, partage et Eucharistie, dans l’esprit de notre devise « Chrétien ! Je prie et je '
                      'travaille. »',
                      'A morning of prayer and reflection: teaching on faith at work, confession, sharing and the '
                      'Eucharist, in the spirit of our motto “Christian! I pray and I work.”')
            ev.save()

    def associations(self):
        for name, (patron, summary, description, charism, mission) in ASSOCIATIONS.items():
            a = m.Association.objects.filter(name=name).first()
            if not a:
                continue
            self.fill(a, 'patron_saint', patron) if patron else None
            self.fill(a, 'summary', summary, old=(OUTDATED.get((name, 'summary')),))
            self.fill(a, 'description', description, old=(OUTDATED.get((name, 'description')),))
            self.fill(a, 'charism', charism)
            self.fill(a, 'mission', mission)
            a.save()

    def misc(self):
        for name, (fr, en) in COMMISSION_NOTES.items():
            c = m.Commission.objects.filter(name=name, proposed=False).first()
            if c:
                self.fill(c, 'note', fr, en)
                c.save()

        project = m.Project.objects.filter(title='Travaux du presbytère').first()
        if project:
            self.fill(project, 'text',
                      'Projet inscrit au programme pastoral 2026-2027. Chacun peut y prendre part : par la prière, par un '
                      'don remis au secrétariat paroissial, par les quêtes spéciales annoncées à la messe, ou en offrant '
                      'son savoir-faire (maçonnerie, menuiserie, électricité, peinture). L’avancement des travaux sera '
                      'publié ici.',
                      'A project of the 2026-2027 pastoral programme. Everyone can take part: through prayer, a gift '
                      'handed to the parish office, the special collections announced at Mass, or by offering skills '
                      '(masonry, carpentry, electrical work, painting). Progress will be published here.',
                      old=('Projet inscrit au programme pastoral 2026-2027. Modalités de soutien à préciser.',))
            project.save()

        communion = m.Sacrament.objects.filter(slug='communion').first()
        if communion:
            self.fill(communion, 'calendar', 'Pendant les fêtes (Noël, Assomption…).', 'During feast days (Christmas, '
                      'the Assumption, etc.).', old=('During the holidays (Christmas, the Assumption, etc.).',))
            communion.save()

        # Ligne « Annonces de la semaine » sans fichier : retirée du site (repasse en brouillon).
        self.count += m.Download.objects.filter(title='Annonces de la semaine', file='', status=m.Status.PUBLISHED) \
            .update(status=m.Status.DRAFT)

        # Premier enseignement du mercredi, en brouillon : un prêtre le relit et le publie.
        if not m.Homily.objects.filter(title=TEACHING_TITLE).exists():
            m.Homily.objects.create(kind='enseignement', date=date(2026, 12, 30), title=TEACHING_TITLE,
                                    excerpt=TEACHING_EXCERPT, text=TEACHING_TEXT, status=m.Status.DRAFT)
            self.count += 1
