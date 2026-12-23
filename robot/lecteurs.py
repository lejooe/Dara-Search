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
    if len(out) < total * .97:
        raise ValueError(f'liste incomplète ({len(out)}/{total})')
    return [dict(titre=k['displayJobTitle'], lieu=' ; '.join(f"{l.get('city') or ''}, {l.get('country') or ''}" for l in k['locations'] or []),
                 url=f"https://{s['hote']}/ux/ats/careersite/1/home/requisition/{k['requisitionId']}?c={s['code']}",
                 publie=jour(k.get('postingEffectiveDate')), limite=jour(k.get('postingExpirationDate')), texte=brut(k.get('externalDescription'))) for k in out]


def oracle(s):
    base = f"https://{s['hote']}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber={s['site']},limit=100"
    j = json.loads(lire(base))['items'][0]
    if len(j['requisitionList']) < min(100, j['TotalJobsCount']):
        raise ValueError('liste incomplète')
    return [dict(titre=k['Title'], lieu=f"{k.get('PrimaryLocation') or ''}, {k.get('PrimaryLocationCountry') or ''}",
                 url=f"https://{s['hote']}/hcmUI/CandidateExperience/en/sites/{s['site']}/job/{k['Id']}", publie=jour(k.get('PostedDate')),
                 limite=jour(k.get('PostingEndDate')), texte=brut(k.get('ShortDescriptionStr')),
                 detail=f"https://{s['hote']}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id=%22{k['Id']}%22,siteNumber={s['site']}") for k in j['requisitionList']]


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
        return json.loads(lire(f"https://{s['hote']}/services/recruiting/v1/jobs", dict(locale=s['langue'], pageNumber=n, sortBy='', keywords='', location='',
            facetFilters={}, brand='', skills=[], categoryId=0, alertId='', rcmCandidateId='')))
    un = page(0); total = un['totalJobs']; res = list(un['jobSearchResult']); taille = len(res)
    if not taille:
        raise ValueError('aucune offre lue')
    with cf.ThreadPoolExecutor(4) as e:
        for p in e.map(page, range(1, -(-total // taille))):
            res += p['jobSearchResult']
    if len(res) < total * .95:
        raise ValueError(f'liste incomplète ({len(res)}/{total})')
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


LECTEURS = dict(greenhouse=greenhouse, ashby=ashby, smartrec=smartrec, csod=csod, oracle=oracle, sf=sf, sftuiles=sftuiles, sfjson=sfjson, wave=wave)
