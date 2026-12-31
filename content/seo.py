"""Référencement : plan du site (sitemap.xml) lu par Google.

Le fichier robots.txt du front-end pointe vers /api/sitemap.xml. Le plan se
construit à chaque lecture : un enseignement publié ou un mouvement ajouté y
entre de lui-même, et un enseignement programmé n'y paraît qu'à sa date.
"""
from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import escape

from . import models as m

# Pages publiques fixes : (adresse, fréquence de changement, priorité).
PAGES = [
    ('/', 'daily', '1.0'),
    ('/messes', 'weekly', '0.9'),
    ('/agenda', 'daily', '0.8'),
    ('/foi', 'weekly', '0.8'),
    ('/priere', 'daily', '0.7'),
    ('/paroisse', 'monthly', '0.7'),
    ('/pretres', 'monthly', '0.6'),
    ('/secteurs', 'monthly', '0.6'),
    ('/mouvements', 'monthly', '0.6'),
    ('/mediatheque', 'weekly', '0.5'),
    ('/contact', 'monthly', '0.6'),
    ('/confidentialite', 'yearly', '0.2'),
]


def _url(base, path, changefreq, priority, lastmod=None):
    parts = [f'<loc>{escape(base + path)}</loc>']
    if lastmod:
        parts.append(f'<lastmod>{lastmod.isoformat()}</lastmod>')
    parts.append(f'<changefreq>{changefreq}</changefreq><priority>{priority}</priority>')
    return f'<url>{"".join(parts)}</url>'


def sitemap(request):
    base = request.build_absolute_uri('/').rstrip('/')
    today = timezone.localdate()
    urls = [_url(base, path, freq, prio) for path, freq, prio in PAGES]
    urls += [_url(base, f'/secteurs/{s.slug}', 'monthly', '0.5') for s in m.Sector.objects.all()]
    urls += [_url(base, f'/mouvements/{a.slug}', 'monthly', '0.5') for a in m.Association.objects.exclude(slug='').filter(platform__isnull=False)]
    homilies = m.Homily.objects.filter(status=m.Status.PUBLISHED, date__lte=today).only('pk', 'date')
    urls += [_url(base, f'/foi/enseignements/{h.pk}', 'yearly', '0.6', h.date) for h in homilies]
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(urls) + '\n</urlset>\n')
    response = HttpResponse(xml, content_type='application/xml; charset=utf-8')
    response['Cache-Control'] = 'public, max-age=3600'
    return response
