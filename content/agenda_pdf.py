"""Lecture d'un programme PDF pour alimenter l'agenda.

Le format attendu est celui du dossier de contenus : un tableau avec une colonne
« Date », une colonne « Événement » (ou Activité / Titre) et, facultativement,
« Public », « Lieu » et « Heure ». Sans tableau détectable, chaque ligne de texte
qui commence par une date est lue comme un événement.

Formats de date reconnus (année facultative, déduite des lignes précédentes) :
  « Dim. 8 nov. 2026 », « Sam. 1er mai 2027 », « Lundi 9 novembre 2026 »,
  « 11-26 nov. 2026 », « Du 11 au 26 novembre 2026 », « 28 nov. - 2 déc. 2026 »,
  « 08/11/2026 », « 2026-11-08 ».
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import date

MONTHS = {
    'jan': 1, 'janv': 1, 'janvier': 1,
    'fev': 2, 'fevr': 2, 'fevrier': 2,
    'mar': 3, 'mars': 3,
    'avr': 4, 'avril': 4,
    'mai': 5,
    'juin': 6,
    'juil': 7, 'juillet': 7,
    'aou': 8, 'aout': 8,
    'sep': 9, 'sept': 9, 'septembre': 9,
    'oct': 10, 'octobre': 10,
    'nov': 11, 'novembre': 11,
    'dec': 12, 'decembre': 12,
}

WEEKDAY = r'(?:lun|mar|mer|jeu|ven|sam|dim)[a-z]*\.?'
DAY = r'(\d{1,2})(?:er)?'
MONTH = r'([a-z]{3,9})\.?'
YEAR = r'(\d{4})'
SEP = r'\s*(?:-|au|a|jusqu\'?au)\s*'

RE_ISO = re.compile(r'^(\d{4})-(\d{2})-(\d{2})')
RE_NUMERIC = re.compile(r'^(?:' + WEEKDAY + r'\s+)?(\d{1,2})[/.](\d{1,2})[/.](\d{2,4})')
RE_RANGE_CROSS = re.compile(
    r'^(?:du\s+)?(?:' + WEEKDAY + r'\s+)?' + DAY + r'\s+' + MONTH + r'(?:\s+' + YEAR + r')?' + SEP
    + r'(?:' + WEEKDAY + r'\s+)?' + DAY + r'\s+' + MONTH + r'(?:\s+' + YEAR + r')?'
)
RE_RANGE_SAME = re.compile(
    r'^(?:du\s+)?(?:' + WEEKDAY + r'\s+)?' + DAY + SEP + r'(?:' + WEEKDAY + r'\s+)?' + DAY + r'\s+' + MONTH
    + r'(?:\s+' + YEAR + r')?'
)
RE_SINGLE = re.compile(r'^(?:le\s+)?(?:' + WEEKDAY + r'\s+)?' + DAY + r'\s+' + MONTH + r'(?:\s+' + YEAR + r')?')

HEADER_ALIASES = {
    'date': {'date', 'dates', 'jour', 'periode', 'quand'},
    'title': {'evenement', 'evenements', 'activite', 'activites', 'titre', 'objet', 'programme', 'intitule'},
    'audience': {'public', 'publics', 'participants', 'cible', 'concerne', 'concernes', 'pour'},
    'place': {'lieu', 'lieux', 'endroit', 'ou'},
    'time': {'heure', 'heures', 'horaire', 'horaires'},
}


def fold(text: str) -> str:
    text = unicodedata.normalize('NFD', text or '')
    text = ''.join(ch for ch in text if unicodedata.category(ch) != 'Mn')
    text = text.lower().replace('’', "'").replace('–', '-').replace('—', '-')
    return re.sub(r'\s+', ' ', text).strip()


def clean(text) -> str:
    return re.sub(r'\s+', ' ', str(text or '')).strip()


def _month(token: str):
    token = token.rstrip('.')
    if token in MONTHS:
        return MONTHS[token]
    for key, value in MONTHS.items():
        if len(token) >= 3 and key.startswith(token):
            return value
    return None


def _year(raw, context_year, month, context_month):
    if raw:
        year = int(raw)
        return year + 2000 if year < 100 else year
    # Pas d'année : on suit l'année des lignes précédentes, en passant à l'année
    # suivante si le mois recule (décembre → janvier).
    if context_month and month < context_month:
        return context_year + 1
    return context_year


def parse_date_range(text: str, context: dict):
    """Renvoie (début, fin, reste_du_texte) ou None. `context` garde l'année et le mois courants."""
    raw = fold(text)
    cy, cm = context.get('year', date.today().year), context.get('month')

    def done(start, end, match):
        context['year'], context['month'] = (end or start).year, (end or start).month
        return start, end, text[len(match.group(0)):] if len(match.group(0)) <= len(text) else ''

    try:
        if m := RE_ISO.match(raw):
            return done(date(int(m[1]), int(m[2]), int(m[3])), None, m)
        if m := RE_NUMERIC.match(raw):
            year = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
            return done(date(year, int(m[2]), int(m[1])), None, m)
        if (m := RE_RANGE_CROSS.match(raw)) and _month(m[2]) and _month(m[5]):
            m1, m2 = _month(m[2]), _month(m[5])
            y2 = _year(m[6], cy, m2, cm)
            y1 = int(m[3]) if m[3] else (y2 - 1 if m1 > m2 else y2)
            return done(date(y1, m1, int(m[1])), date(y2, m2, int(m[4])), m)
        if (m := RE_RANGE_SAME.match(raw)) and _month(m[3]):
            month = _month(m[3])
            year = _year(m[4], cy, month, cm)
            return done(date(year, month, int(m[1])), date(year, month, int(m[2])), m)
        if (m := RE_SINGLE.match(raw)) and _month(m[2]):
            month = _month(m[2])
            year = _year(m[3], cy, month, cm)
            return done(date(year, month, int(m[1])), None, m)
    except ValueError:
        return None
    return None


def guess_category(title: str, audience: str = '') -> str:
    hay = fold(f'{title} {audience}')
    if 'recollection' in hay:
        return 'recollection'
    if 'jeune' in hay:
        return 'jeunes'
    if 'secteur' in hay or 'cev' in hay:
        return 'secteur'
    if 'messe' in hay or 'liturg' in hay or 'adoration' in hay:
        return 'liturgie'
    return 'paroisse'


@dataclass
class ParsedRow:
    date: str
    date_end: str | None
    title: str
    audience: str = ''
    place: str = ''
    time: str = ''
    category: str = 'paroisse'
    raw: str = ''
    page: int = 0


@dataclass
class ParseResult:
    rows: list = field(default_factory=list)
    ignored: list = field(default_factory=list)
    method: str = ''

    def as_dict(self):
        return {'rows': [asdict(r) for r in self.rows], 'ignored': self.ignored, 'method': self.method}


def _header_map(row):
    mapping = {}
    for index, cell in enumerate(row):
        key = fold(clean(cell)).strip(' :')
        for target, aliases in HEADER_ALIASES.items():
            if target not in mapping and (key in aliases or key.split(' ')[0] in aliases):
                mapping[target] = index
    return mapping if 'date' in mapping and 'title' in mapping else None


def _rows_from_tables(pdf, result, context):
    found = False
    for page_number, page in enumerate(pdf.pages, start=1):
        for table in page.extract_tables() or []:
            header = None
            for row in table:
                cells = [clean(c) for c in row]
                if not any(cells):
                    continue
                maybe_header = _header_map(cells)
                if maybe_header:
                    header = maybe_header
                    continue
                if header is None:
                    # Tableau sans en-tête reconnu : on ne l'utilise que si la 1re colonne est une date.
                    if not parse_date_range(cells[0], dict(context)):
                        continue
                    header = {'date': 0, 'title': 1}
                    if len(cells) > 2:
                        header['audience'] = 2

                def get(name):
                    idx = header.get(name)
                    return cells[idx] if idx is not None and idx < len(cells) else ''

                date_text, title = get('date'), get('title')
                parsed = parse_date_range(date_text, context) if date_text else None
                if not parsed or not title:
                    if date_text or title:
                        result.ignored.append({'page': page_number, 'text': ' | '.join(c for c in cells if c),
                                               'reason': 'date non reconnue' if title else 'titre manquant'})
                    continue
                start, end, _ = parsed
                audience = get('audience')
                result.rows.append(ParsedRow(
                    date=start.isoformat(), date_end=end.isoformat() if end else None, title=title,
                    audience=audience, place=get('place'), time=get('time'),
                    category=guess_category(title, audience), raw=' | '.join(c for c in cells if c), page=page_number,
                ))
                found = True
    return found


def _rows_from_text(pdf, result, context):
    for page_number, page in enumerate(pdf.pages, start=1):
        for line in (page.extract_text() or '').splitlines():
            line = clean(line)
            if not line:
                continue
            parsed = parse_date_range(line, context)
            if not parsed:
                continue
            start, end, rest = parsed
            title = clean(rest).lstrip(':-–— ').strip()
            if len(title) < 3:
                result.ignored.append({'page': page_number, 'text': line, 'reason': 'titre manquant'})
                continue
            result.rows.append(ParsedRow(
                date=start.isoformat(), date_end=end.isoformat() if end else None, title=title,
                category=guess_category(title), raw=line, page=page_number,
            ))


def parse_agenda_pdf(file_obj, default_year=None) -> ParseResult:
    import pdfplumber

    result = ParseResult()
    context = {'year': default_year or date.today().year, 'month': None}
    with pdfplumber.open(file_obj) as pdf:
        if _rows_from_tables(pdf, result, context):
            result.method = 'tableau'
        else:
            result.ignored.clear()
            context = {'year': default_year or date.today().year, 'month': None}
            _rows_from_text(pdf, result, context)
            result.method = 'texte'
    return result
