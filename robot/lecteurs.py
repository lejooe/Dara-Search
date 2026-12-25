"""Lecture des sites de recrutement. Chaque lecteur renvoie une liste d'offres brutes :
{titre, lieu, url, publie, limite, texte}. Il lève une exception si le site ne répond pas comme prévu."""
import concurrent.futures as cf, datetime as dt, html, json, re, time, urllib.error, urllib.parse, urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (compatible; DaraJobs/1.0; +https://www.dara-advisory.com/jobs/)', 'Accept-Language': 'en,fr'}
PAYS_SF = ["Cote d'Ivoire", 'Senegal', 'Benin', 'Cameroon', 'Togo', 'Mali', 'Burkina Faso', 'Gabon', 'Congo', 'Guinea',
           'Madagascar', 'Nigeria', 'Ghana', 'Kenya', 'Rwanda', 'Uganda', 'Tanzania', 'Ethiopia', 'Egypt', 'South Africa']


def lire(url, corps=None, entetes=None, essais=3):
    for n in range(essais):
        try:
            req = urllib.request.Request(url, data=json.dumps(corps).encode() if corps is not None else None,
                                         headers={**UA, **({'Content-Type': 'application/json'} if corps is not None else {}), **(entetes or {})})
            return urllib.request.urlopen(req, timeout=40).read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404, 410) or n == essais - 1:
                raise
        except Exception:
            if n == essais - 1:
                raise
        time.sleep(3 * (n + 1))


def brut(t):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html.unescape(html.unescape(t or '')))).strip()


def jour(s):
    s = brut(str(s or ''))
    if not s:
        return ''
    if s.isdigit():
        return dt.datetime.fromtimestamp(int(s) / 1000, dt.timezone.utc).date().isoformat()
    if re.match(r'\d{4}-\d\d-\d\d', s):
        return s[:10]
    for f in ('%m/%d/%Y', '%m/%d/%y', '%b %d, %Y', '%d %b %Y', '%d-%b-%Y'):
        try:
            return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError:
            pass
    return ''


def fiche_json(page):
    """Fiche JobPosting que beaucoup de sites joignent à leur page pour Google."""
    for b in re.findall(r'(?s)<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page):
        try:
            j = json.loads(b, strict=False)
            for k in j if isinstance(j, list) else j.get('@graph', [j]):
                if k.get('@type') == 'JobPosting':
                    return k
        except (ValueError, AttributeError):
            pass
    return {}


def greenhouse(s):
    j = json.loads(lire(f"https://boards-api.greenhouse.io/v1/boards/{s['code']}/jobs?content=true"))
    return [dict(titre=k['title'], lieu=k['location']['name'], url=k['absolute_url'], publie=jour(k.get('first_published')),
                 limite=jour(k.get('application_deadline')), texte=brut(k.get('content'))) for k in j['jobs']]


def ashby(s):
    j = json.loads(lire(f"https://api.ashbyhq.com/posting-api/job-board/{s['code']}"))
    return [dict(titre=k['title'], lieu=' ; '.join([k.get('location') or ''] + [x.get('location', '') for x in k.get('secondaryLocations') or []]),
                 url=k['jobUrl'], publie=jour(k.get('publishedAt')), limite='', texte=brut(k.get('descriptionPlain'))) for k in j['jobs']]


def smartrec(s):
    base = f"https://api.smartrecruiters.com/v1/companies/{s['code']}/postings?limit=100"
    p = json.loads(lire(base)); c = p['content']
    for o in range(100, p['totalFound'], 100):
        c += json.loads(lire(f'{base}&offset={o}'))['content']
    c = list({k['id']: k for k in c}.values())
    if len(c) < p['totalFound'] * .97:
        raise ValueError(f"liste incomplète ({len(c)}/{p['totalFound']})")
    return [dict(titre=k['name'], lieu=f"{k['location'].get('city', '')}, {(k['location'].get('country') or '').upper()}",
                 url=f"https://jobs.smartrecruiters.com/{s['code']}/{k['id']}", publie=jour(k['releasedDate']), limite='', texte='',
                 detail=f"https://api.smartrecruiters.com/v1/companies/{s['code']}/postings/{k['id']}") for k in c]


def csod(s):
    page = lire(f"https://{s['hote']}/ux/ats/careersite/1/home?c={s['code']}")
    jeton = re.search(r'"token":"([^"]+)"', page)[1]; nuage = re.search(r'"cloud":"([^"]+)"', page)[1]
    out, n, total = [], 1, 1
    while len(out) < total:
        d = json.loads(lire(nuage + 'rec-job-search/external/jobs', dict(careerSiteId=1, careerSitePageId=1, pageNumber=n, pageSize=50, cultureId=1,
            searchText='', cultureName='en-US', states=[], countryCodes=[], cities=[], placeID='', radius=None, postingsWithinDays=None,
            customFieldCheckboxKeys=[], customFieldDropdowns=[], customFieldRadios=[]), {'Authorization': 'Bearer ' + jeton}))['data']
        total = d['totalCount']
        if not d['requisitions']:
            break
        out += d['requisitions']; n += 1
    out = list({k['requisitionId']: k for k in out}.values())
    if len(out) < total * .97:
        raise ValueError(f'liste incomplète ({len(out)}/{total})')
    return [dict(titre=k['displayJobTitle'], lieu=' ; '.join(f"{l.get('city') or ''}, {l.get('country') or ''}" for l in k['locations'] or []),
                 url=f"https://{s['hote']}/ux/ats/careersite/1/home/requisition/{k['requisitionId']}?c={s['code']}",
                 publie=jour(k.get('postingEffectiveDate')), limite=jour(k.get('postingExpirationDate')), texte=brut(k.get('externalDescription'))) for k in out]


def oracle(s):
    base = f"https://{s['hote']}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber={s['site']},limit=100"
    j = json.loads(lire(base))['items'][0]; tout = list(j['requisitionList']); total = j['TotalJobsCount']
    for o in range(100, total, 100):
        tout += json.loads(lire(f'{base},offset={o}'))['items'][0]['requisitionList']
    tout = list({k['Id']: k for k in tout}.values())
    if len(tout) < total * .95:
        raise ValueError(f'liste incomplète ({len(tout)}/{total})')
    return [dict(titre=k['Title'], lieu=f"{k.get('PrimaryLocation') or ''}, {k.get('PrimaryLocationCountry') or ''}",
                 url=f"https://{s['hote']}/hcmUI/CandidateExperience/en/sites/{s['site']}/job/{k['Id']}", publie=jour(k.get('PostedDate')),
                 limite=jour(k.get('PostingEndDate')), texte=brut(k.get('ShortDescriptionStr')),
                 detail=f"https://{s['hote']}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id=%22{k['Id']}%22,siteNumber={s['site']}") for k in tout]


def sf(s):
    """SuccessFactors classique : une recherche par pays. Une page « aucun résultat » affiche des offres sans rapport : on l'ignore."""
    vues, reponses = {}, 0
    for p in PAYS_SF:
        debut = 0
        while True:
            t = lire(f"https://{s['hote']}/search/?q=&locationsearch={urllib.parse.quote_plus(p)}&startrow={debut}")
            if 'jobTitle-link' not in t and 'searchresults' not in t.lower() and 'noresults' not in t.lower().replace('-', ''):
                raise ValueError('page de résultats non reconnue')
            reponses += 1
            total = re.search(r'(?:of|sur)\s*<b>([\d,. ]+)', t)
            if re.search(r'no open positions matching|no results|aucun (?:poste|résultat)', t, re.I) or not total:
                break
            lignes = re.findall(r'(?s)<tr class="data-row.*?</tr>', t)
            for l in lignes:
                m = re.search(r'href="([^"]+)"[^>]*class="jobTitle-link"[^>]*>(.*?)</a>', l, re.S)
                if not m:
                    continue
                lieu = re.search(r'(?s)class="jobLocation">(.*?)</span>', l); d = re.search(r'(?s)class="jobDate[^"]*">(.*?)</span>', l)
                u = f"https://{s['hote']}{html.unescape(m[1])}"
                vues[u] = dict(titre=brut(m[2]), lieu=brut(lieu[1]) if lieu and brut(lieu[1]) else p, url=u, publie=jour(d[1]) if d else '', limite='', texte='', detail=u)
            debut += len(lignes)
            if not lignes or debut >= int(re.sub(r'\D', '', total[1])):
                break
    return list(vues.values())


def sftuiles(s):
    out, debut, total = {}, 0, 1
    while debut < total:
        t = lire(f"https://{s['hote']}/search/?q=&locationsearch=&startrow={debut}")
        n = re.search(r'Showing \d+ to \d+ of (\d+)', t)
        if not n:
            raise ValueError('page de résultats non reconnue')
        total = int(n[1]); blocs = re.split(r'(?=<li class="job-tile)', t)[1:]
        for bloc in blocs:
            m = re.search(r'class="jobTitle-link[^>]*href="([^"]+)"[^>]*>(.*?)</a>', bloc, re.S)
            if m:
                ch = dict((a, brut(b)) for a, b in re.findall(r'(?s)id="job-\d+-desktop-section-(\w+)-value"[^>]*>(.*?)</div>', bloc))
                u = f"https://{s['hote']}{html.unescape(m[1])}"
                out[u] = dict(titre=brut(m[2]), lieu=ch.get('location') or ch.get('city') or ch.get('country') or '', url=u, publie=jour(ch.get('date')), limite='', texte='', detail=u)
        if not blocs:
            break
        debut += len(blocs)
    if len(out) < total * .9:
        raise ValueError(f'liste incomplète ({len(out)}/{total})')
    return list(out.values())


def sfjson(s):
    def page(n):
        return json.loads(lire(f"https://{s['hote']}/services/recruiting/v1/jobs", dict(locale=s['langue'], pageNumber=n, sortBy='date', keywords='', location='',
            facetFilters={}, brand='', skills=[], categoryId=0, alertId='', rcmCandidateId='')))
    un = page(0); total = un['totalJobs']; res = list(un['jobSearchResult']); taille = len(res)
    if not taille:
        raise ValueError('aucune offre lue')
    with cf.ThreadPoolExecutor(4) as e:
        for p in e.map(page, range(1, -(-total // taille))):
            res += p['jobSearchResult']
    uniques = len({r['response']['id'] for r in res})
    if uniques < total * .95:
        raise ValueError(f'liste incomplète ({uniques}/{total})')
    out = []
    for k in (r['response'] for r in res):
        d = (k.get('unifiedStandardStart') or '').split('/')
        pub = f'{d[2]}-{d[1]}-{d[0]}' if len(d) == 3 and len(d[2]) == 4 else ''
        u = f"https://{s['hote']}/job/{k['unifiedUrlTitle']}/{k['id']}-{s['langue']}/"
        out.append(dict(titre=k['unifiedStandardTitle'], lieu=' ; '.join(brut(x) for x in k.get('jobLocationShort') or []), url=u, publie=pub, limite='', texte='', detail=u))
    return out


def wave(s):
    t = lire('https://www.wave.com/en/careers/'); out = []
    for b in re.findall(r'(?s)<div class="opening"(.*?)</div>', t):
        m = re.search(r'href="([^"]+/careers/job/\d+/?)"[^>]*>(.*?)</a>', b, re.S); l = re.search(r'(?s)class="location">(.*?)</span>', b)
        if m:
            u = urllib.parse.urljoin('https://www.wave.com', m[1])
            out.append(dict(titre=brut(m[2]), lieu=brut(l[1]) if l else '', url=u, publie='', limite='', texte='', detail=u))
    if not out:
        raise ValueError('aucune offre lue')
    return out


def talentsoft(s):
    """Cartes paginées ; la localisation est la dernière ligne de la carte."""
    out, n, total = {}, 1, 1
    while len(out) < total and n < 80:
        t = lire(f"https://{s['hote']}/offre-de-emploi/liste-offres.aspx?page={n}&LCID=1036")
        m = re.search(r'\((\d+) offres?', t)
        if not m:
            raise ValueError('page de résultats non reconnue')
        total = int(m[1]); avant = len(out)
        for b in re.split(r'(?=<div class="ts-offer-card Layer")|(?=<li[^>]+class="ts-offer-list-item)', t)[1:]:
            a = re.search(r'(?s)href="(/[^"]+_\d+\.aspx)"[^>]*>(.*?)</a>', b)
            if a:
                u = f"https://{s['hote']}{html.unescape(a[1])}"
                li = [brut(x) for x in re.findall(r'(?s)<li[^>]*>(.*?)</li>', b)]
                d = re.search(r'\b(\d\d)/(\d\d)/(\d{4})\b', ' '.join(li[:3]))
                utile = [x for x in li[:6] if x and not re.search(r'\(\d+\)$', x) and not re.search(r'\d\d/\d\d/\d{4}', x) and not re.match(r'(?:CD[ID]|Stage|VIE|Alternance|Int[eé]rim)$', x)]
                lieux = [x for x in utile if not re.match(r'R[eé]f', x)]
                out[u] = dict(titre=brut(a[2]), lieu=' ; '.join(lieux), entite=' ; '.join(x for x in utile if x not in lieux), url=u,
                              publie=f'{d[3]}-{d[2]}-{d[1]}' if d else '', limite='', texte='', detail=u)
        if len(out) == avant:
            break
        n += 1
    if len(out) < total * .95:
        raise ValueError(f'liste incomplète ({len(out)}/{total})')
    return list(out.values())


def workable(s):
    j = json.loads(lire(f"https://apply.workable.com/api/v1/widget/accounts/{s['code']}?details=true"))
    return [dict(titre=k['title'], lieu=' ; '.join(f"{l.get('city') or ''}, {l.get('countryCode') or ''}" for l in k.get('locations') or [k]),
                 url=k['url'], publie=jour(k.get('published_on')), limite='', texte=brut(k.get('description'))) for k in j['jobs']]


def breezy(s):
    return [dict(titre=k['name'], lieu=' ; '.join(f"{l.get('city') or ''}, {(l.get('country') or {}).get('id') or ''}" for l in k.get('locations') or [k['location']]),
                 url=k['url'], publie=jour(k.get('published_date')), limite='', texte='', detail=k['url']) for k in json.loads(lire(f"https://{s['code']}.breezy.hr/json"))]


def teamtailor(s):
    t = lire(f"https://{s['hote']}/jobs.rss?per_page=200"); out = []
    if '<channel>' not in t:
        raise ValueError('flux non reconnu')
    for b in re.findall(r'(?s)<item>(.*?)</item>', t):
        v = lambda c: (re.search(rf'(?s)<{c}>(.*?)</{c}>', b) or ['', ''])[1]
        d = re.search(r'\d{1,2} \w{3} \d{4}', v('pubDate'))
        out.append(dict(titre=brut(v('title')), lieu=' ; '.join(f'{brut(a)}, {brut(c)}' for a, c in re.findall(r'(?s)<tt:city>(.*?)</tt:city>.*?<tt:country>(.*?)</tt:country>', b)),
                        url=v('link').strip(), publie=jour(d[0]) if d else '', limite='', texte=brut(v('description'))))
    return out


def jazz(s):
    t = lire(f"https://{s['code']}.applytojob.com/apply"); out = []
    for u, a, l in re.findall(r"""(?s)<h3 class='list-group-item-heading'>\s*<a href="([^"]+)">(.*?)</a>.*?fa-map-marker'></i>(.*?)</li>""", t):
        out.append(dict(titre=brut(a), lieu=brut(l), url=u, publie='', limite='', texte='', detail=u))
    if not out and 'resumator' not in t:
        raise ValueError('page non reconnue')
    return out


def recruitee(s):
    return [dict(titre=k['title'], lieu=' ; '.join(f"{l.get('city') or ''}, {l.get('country_code') or ''}" for l in k.get('locations') or [k]), url=k['careers_url'],
                 publie=jour(k.get('published_at')), limite=jour(k.get('close_at')), texte=brut((k.get('description') or '') + ' ' + (k.get('requirements') or '')))
            for k in json.loads(lire(f"https://{s['code']}.recruitee.com/api/offers/"))['offers']]


def phenom(s):
    """Une requête par lot de pays ; le total par pays est relu pour contrôler que tout est là."""
    def page(debut, choix):
        return json.loads(lire(f"https://{s['hote']}/widgets", dict(lang=s['langue'], deviceType='desktop', country=s['pays'], pageName='search-results', ddoKey='refineSearch',
            sortBy='', subsearch='', jobs=True, counts=True, all_fields=['country'], size=100, clearAll=False, jdsource='facets', isSliderEnable=False, pageId='page1',
            siteType='external', keywords='', refNum=s['ref'], selected_fields=choix, **{'from': debut, 'global': True})))['refineSearch']
    ag = [a for a in page(0, {})['data']['aggregations'] if a['field'] == 'country'][0]['value']
    choix = [p for p in ag if re.search(s['zone'], p, re.I)]
    out, total = {}, sum(ag[p] for p in choix)
    while choix and len(out) < total:
        lot = page(len(out), {'country': choix})['data']['jobs']
        if not lot:
            break
        for k in lot:
            u = f"https://{s['hote']}/{s['chemin']}/job/{k['jobSeqNo']}/"
            out[u] = dict(titre=k['title'], lieu=f"{k.get('city') or ''}, {k.get('country') or ''}", url=u, publie=jour(k.get('postedDate')), limite='', texte='', detail=u)
    if len(out) < total * .9:
        raise ValueError(f'liste incomplète ({len(out)}/{total})')
    return list(out.values())


def vinci(s):
    """Plan du site : la ville est dans l'adresse. Seules les fiches de la zone sont ouvertes."""
    x = lire('https://jobs.vinci.com/sitemap.xml'); tout = {}
    for u in re.findall(r'<loc>([^<]+/(?:job|emploi|empleo|stelle)/[^<]+)</loc>', x):
        tout.setdefault(u.rstrip('/').rsplit('/', 1)[1], u)
    if len(tout) < 1000:
        raise ValueError('plan du site incomplet')
    out = []
    for u in tout.values():
        v = u.split('/')[5].replace('-', ' ').title().replace('N Djamena', "N'Djamena")
        o = dict(titre=u.split('/')[6].replace('-', ' '), lieu=v, url=u, publie='', limite='', texte='')
        if re.search(s['zone'], v, re.I):
            f = fiche_json(lire(u))
            if f:
                o.update(titre=brut(f['title']), publie=jour(f.get('datePosted')), limite='', texte=brut(f.get('description')) or 'x')
        out.append(o)
    return out


def totalenergies(s):
    """Liste paginée par 20, pays affiché. On lit jusqu'à la première page vide."""
    def page(n):
        t = lire(f'https://jobs.totalenergies.com/fr_FR/careers/SearchJobs/?jobRecordsPerPage=20&jobOffset={20 * n}'); l = []
        for b in re.split(r'(?=<h3 class="article__header__text__title)', t)[1:]:
            a = re.search(r'(?s)<a class="link" href="([^"]+/JobDetail/[^"]+)"[^>]*>(.*?)</a>', b)
            c = dict(re.findall(r'list-item-(\w+)">([^<]*)<', b))
            if a:
                d = re.match(r'(\d\d)-(\d\d)-(\d{4})', c.get('jobCreationDate', ''))
                l.append(dict(titre=brut(a[2]), lieu=html.unescape(c.get('jobCountry', '')), url=html.unescape(a[1]), publie=f'{d[3]}-{d[2]}-{d[1]}' if d else '', limite='', texte='', detail=html.unescape(a[1])))
        return l
    out, n = {}, 0
    with cf.ThreadPoolExecutor(4) as e:
        while n < 200:
            lots = list(e.map(page, range(n, n + 8))); n += 8
            for l in lots:
                out.update({o['url'].rsplit('/', 1)[1]: o for o in l})
            if not all(lots):
                break
    if len(out) < 100:
        raise ValueError(f'liste trop courte ({len(out)})')
    return list(out.values())


def onu(s):
    """Cadres internationaux (P, D, FS) et cadres nationaux (NPO, signalés « national »). Les postes GS, recrutés sur place, sont écartés."""
    j = json.loads(lire('https://careers.un.org/api/public/opening/jo/list/filteredV2/en', {'filterConfig': {'keyword': ''}, 'pagination': {'page': 0, 'itemPerPage': 2000, 'sortBy': 'startDate', 'sortDirection': -1}}))['data']
    if len(j['list']) < j['count'] * .95:
        raise ValueError('liste incomplète')
    return [dict(titre=k['postingTitle'], lieu=' ; '.join(d['description'].title() for d in k.get('dutyStation') or []), url=f"https://careers.un.org/jobSearchDescription/{k['jobId']}?language=en",
                 publie=jour(k.get('startDate')), limite=jour(k.get('endDate')), texte=brut(k.get('jobDescription')), national=k['categoryCode'] == 'NPO') for k in j['list'] if k['categoryCode'] in ('PD', 'FS', 'NPO')]


def socium(s):
    """SociumJob héberge les offres de plusieurs dizaines d'entreprises africaines : l'employeur est celui de l'annonce."""
    def page(n):
        return json.loads(lire('https://sociumjob.com/api/jobs/get-all-jobs', dict(page=n, limit=20, sortBy='publicationDate', sortByDirection='desc')))
    un = page(1); res = {k['id']: k for k in un['results']}
    for n in range(2, un['totalPages'] + 1):
        res.update({k['id']: k for k in page(n)['results']})
    if len(res) < un['total'] * .95:
        raise ValueError(f"liste incomplète ({len(res)}/{un['total']})")
    return [dict(titre=k['title'], employeur=brut((k.get('companyDetails') or {}).get('name')), logo=(k.get('companyDetails') or {}).get('logo') or '', lieu=f"{k.get('city') or ''}, {(k.get('jobCountry') or {}).get('code') or ''}",
                 url=f"https://sociumjob.com/jobs/{k['slug']}", publie=jour(k.get('publicationDate')), limite=jour(k.get('applicationDeadline') or k.get('closeDate')),
                 texte=brut((k.get('description') or '') + ' ' + (k.get('bestCandidateProfil') or '')) + f" . Expérience : {k.get('experienceLevel') or ''} d'expérience") for k in res.values()
            if not k.get('archive') and not k.get('isSpontaneous')]


def bamboo(s):
    base = f"https://{s['code']}.bamboohr.com/careers"; out = []
    for k in json.loads(lire(base + '/list'))['result']:
        d = json.loads(lire(f"{base}/{k['id']}/detail"))['result']['jobOpening']; l = d.get('location') or {}
        out.append(dict(titre=k['jobOpeningName'], lieu=', '.join(x for x in (l.get('city'), l.get('state'), l.get('addressCountry')) if x) or ', '.join(x for x in ((d.get('atsLocation') or {}).get('city'), (d.get('atsLocation') or {}).get('country')) if x),
                        url=f"{base}/{k['id']}", publie=jour(d.get('datePosted')), limite='', texte=brut(d.get('description'))))
    return out


def pinpoint(s):
    out = []
    for k in json.loads(lire(f"https://{s['code']}.pinpointhq.com/postings.json"))['data']:
        l = k.get('location') or {}
        out.append(dict(titre=k['title'], lieu=', '.join(x for x in (l.get('city'), l.get('province'), l.get('name')) if x), url=k['url'], publie='', limite=jour(k.get('deadline_at')),
                        texte=brut(' '.join(str(k.get(c) or '') for c in ('description', 'key_responsibilities', 'skills_knowledge_expertise')))))
    return out


def liens(s):
    """Sites faits à la main : on suit les liens d'offres d'une page, puis on lit chaque fiche."""
    adresses, k = {}, 0
    for p in s['pages']:
        t = lire(p); k += len(t)
        for u in re.findall(r'href=["\']([^"\'#?]+)', t):
            u = urllib.parse.urljoin(p, html.unescape(u))
            if re.search(s['motif'], u) and u.rstrip('/') not in [x.rstrip('/') for x in s['pages']]:
                adresses[u.rstrip('/')] = u
    if k < 3000:
        raise ValueError('page non reconnue')
    def fiche(u):
        t = lire(u); f = fiche_json(t); corps = brut(re.sub(r'(?s)<(script|style|nav|header|footer|noscript)\b.*?</\1>', ' ', t))
        h = re.search(r'(?s)<h1[^>]*>((?:(?!Footer).)*?)</h1>', t); nom = brut(f.get('title') or (h and h[1]) or '') or brut(re.search(r'(?s)<title>(.*?)</title>', t)[1])
        nom = re.split(r'\s+[-–|]\s+(?=[^-–|]*$)', nom)[0] if not f.get('title') and not (h and brut(h[1])) else nom
        l = f.get('jobLocation') or []; l = l if isinstance(l, list) else [l]
        a = ' ; '.join(', '.join(str(x.get('address', {}).get(c, '')) for c in ('addressLocality', 'addressCountry')) for x in l if isinstance(x, dict) and isinstance(x.get('address'), dict))
        if not re.search(r'\w', a):
            m = re.search(r'(?:Localisation|Lieu(?: de travail| du poste| d.affectation)?|Location|Job location)\s*:?\s*(.{3,70})', corps); a = re.split(r'\s?(?:Date de publication|Valide jusqu)|\s(?:Apply|Postuler|Date limite|Close|[A-Z]{5,})\b', m[1])[0] if m else ''
        lim = re.search(r'(?:Date limite|Valide jusqu.au|Closing (?:on|date)|Deadline)[^\d]{0,40}(\d{1,2})[ /-](\w+)[ /-](\d{4})', corps, re.I); fin = ''
        if lim:
            mois = {x: i + 1 for i, x in enumerate('jan fév mar avr mai jui jul aoû sep oct nov déc'.split())}
            m2 = lim[2].lower(); num = int(m2) if m2.isdigit() else 7 if m2.startswith('juil') else 6 if m2.startswith('juin') else mois.get(m2[:3])
            if num: fin = f'{lim[3]}-{num:02d}-{int(lim[1]):02d}'
        pub = re.search(r'(?:article:published_time" content=|datePublished":\s*)"(\d{4}-\d\d-\d\d)', t)
        return dict(titre=nom, lieu=a, entite=s.get('pays', ''), url=u, publie=jour(f.get('datePosted')) or (pub[1] if pub else ''), limite=jour(f.get('validThrough')) or fin, texte=corps[:6000])
    def essaie(u):
        try: return fiche(u)
        except Exception: return None
    with cf.ThreadPoolExecutor(3) as e:
        lues = list(e.map(essaie, list(adresses.values())[:60]))
    out = [o for o in lues if o]
    if len(out) < len(lues) * .7:
        raise ValueError(f'fiches illisibles ({len(out)}/{len(lues)})')
    return out


ZONE = re.compile(r"ivoire|ivory coast|s[eé]n[eé]gal|\bb[eé]nin|camero|\btogo|\bmali\b|burkina|gabon|congo|guin[eé]|madagascar|\bniger|ghana|kenya|rwanda|uganda|tanzania|ethiopia|egypt|south africa|angola|mozambique|zambia|\bchad\b|burundi|zimbabwe|malawi|namibia|botswana|abidjan|dakar|lagos|nairobi|accra|johannesburg|cairo|douala|kinshasa|cape town|abuja|kigali|kampala|addis", re.I)


def workday(s):
    """On lit les filtres de lieu du site, on garde ceux de la zone, puis toutes les pages."""
    base = f"https://{s['hote']}/wday/cxs/{s['hote'].split('.')[0]}/{s['site']}"
    def page(debut, choix):
        return json.loads(lire(base + '/jobs', dict(appliedFacets=choix, limit=20, offset=debut, searchText='')))
    un = page(0, {}); choix = {}
    def cherche(l, param):
        for v in l:
            if v.get('values'): cherche(v['values'], v.get('facetParameter') or param)
            elif param and re.search('locat|countr', param, re.I) and v.get('id') and ZONE.search(v.get('descriptor') or ''): choix.setdefault(param, []).append(v['id'])
    cherche(un.get('facets') or [], None)
    if not choix:
        if un['total'] > 200:
            return [dict(titre='-', lieu='', url=f"{base}/vide", publie='', limite='', texte='')]  # aucun poste dans la zone
        param, filtre = '', {}
    else:  # un seul type de filtre : les cumuler ferait une intersection
        param = max(choix, key=lambda p: ('ountry' in p, len(choix[p]))); filtre = {param: choix[param]}
    out, total, debut = {}, 1, 0
    while debut < total and debut < 1000:
        p = page(debut, filtre); total = p['total'] if debut == 0 else total
        for k in p['jobPostings']:
            if k.get('externalPath'):
                u = f"https://{s['hote']}/{s['site']}{k['externalPath']}"; j = re.search(r'(\d+)\+? Day', k.get('postedOn') or '')
                n = 0 if 'Today' in (k.get('postedOn') or '') else 1 if 'Yesterday' in (k.get('postedOn') or '') else int(j[1]) if j else 0
                if j and '+' in k['postedOn']: n = 45
                out[u] = dict(titre=k['title'], lieu=(k.get('locationsText') or '') + ' ; ' + k['externalPath'].split('/')[2].replace('-', ' '), url=u, publie=(dt.date.today() - dt.timedelta(days=n)).isoformat(), limite='', texte='', detail=base + k['externalPath'])
        debut += 20
    if len(out) < total * .9:
        raise ValueError(f'liste incomplète ({len(out)}/{total})')
    return list(out.values())


def endeavour(s):
    t = lire('https://www.endeavourmining.com/careers/job-opportunities/'); out = []
    for b in re.split(r'(?=<div class="[^"]*filter__item")', t)[1:]:
        a = re.search(r'<a href="(/careers/job-opportunities/[^"]+)"', b); n = re.search(r'(?s)data-title="Job title">(.*?)</div>', b); p = re.search(r'(?s)data-title="Country">(.*?)</div>', b)
        if a and n:
            u = 'https://www.endeavourmining.com' + html.unescape(a[1]); out.append(dict(titre=brut(n[1]), lieu=brut(p[1]) if p else '', url=u, publie='', limite='', texte='', detail=u))
    if 'job-listings' not in t:
        raise ValueError('page non reconnue')
    return out


LECTEURS = dict(endeavour=endeavour, workday=workday, socium=socium, bamboo=bamboo, pinpoint=pinpoint, liens=liens, totalenergies=totalenergies, onu=onu, vinci=vinci, phenom=phenom, talentsoft=talentsoft, workable=workable, breezy=breezy, teamtailor=teamtailor, jazz=jazz, recruitee=recruitee, greenhouse=greenhouse, ashby=ashby, smartrec=smartrec, csod=csod, oracle=oracle, sf=sf, sftuiles=sftuiles, sfjson=sfjson, wave=wave)
