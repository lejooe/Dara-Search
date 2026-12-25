"""Robot Dara Jobs. Usage : python robot/robot.py [essai|publier]
essai   : écrit robot/essai/ (rapport et liste proposée), la page en ligne ne change pas.
publier : écrit aussi jobs/jobs.json, seulement si tous les contrôles passent."""
import collections, concurrent.futures as cf, datetime as dt, html, json, os, re, sys, unicodedata, urllib.error, urllib.parse
from pathlib import Path
import lecteurs as L

ICI = Path(__file__).parent; RACINE = ICI.parent
PLAFOND, AGE_MAX, AGE_MANUEL = 10, 90, 45

PAYS = {  # code : (ISO3, motif de noms et villes)
 'ci': ('CIV', "ivoire|ivory coast|abidjan|yamoussoukro|bouak[eé]|san[- ]p[eé]dro"), 'sn': ('SEN', 's[eé]n[eé]gal|dakar|thi[eè]s|diogo'), 'bj': ('BEN', r'b[eé]nin(?! city)|cotonou|parakou'),
 'cm': ('CMR', 'camero(?:on|un)|cameroun|douala|yaound|kribi'), 'tg': ('TGO', r'\btogo\b|lom[eé]\b'), 'ml': ('MLI', r'\bmali\b|bamako'), 'bf': ('BFA', 'burkina|ouagadougou'),
 'ne': ('NER', r'\bniger\b|niamey'), 'gn': ('GIN', r'(?<!papua new )(?<!equatorial )guin[eé]e?a?\b(?![- ](?:bissau|[eé]quatoriale))|conakry'), 'ga': ('GAB', r'\bgabon\b|libreville|port-gentil'),
 'cd': ('COD', r'\brdc\b|\bdrc\b|d[eé]mocratique du congo|congo,? r[eé]publique d[eé]mocratique|democratic republic|dr congo|kinshasa|lubumbashi|kolwezi|\bgoma\b'), 'cg': ('COG', r'(?<!mocratique )(?<!mocratique du )r[eé]publique du congo|(?<!du )(?<!dr )(?<!the )\bcongo\b(?!,? (?:the )?(?:democratic|r[eé]publique d[eé]mocratique))|brazzaville|pointe[- ]noire'),
 'mg': ('MDG', 'madagascar|antananarivo|tamatave|toamasina'), 'km': ('COM', r'\bcomor(?:es|os)\b|moroni'), 'dj': ('DJI', 'djibouti'), 'td': ('TCD', r'\btchad\b|\bchad\b|n.?djam[eé]na'), 'cf': ('CAF', 'centrafrique|central african'),
 'bi': ('BDI', 'burundi|bujumbura|muramvya'), 'rw': ('RWA', 'rwanda|kigali'), 'ng': ('NGA', r'nigeria|\blagos\b|abuja|port harcourt|obajana'), 'gh': ('GHA', r'\bghana\b|accra|kumasi'),
 'ke': ('KEN', r'\bkenya\b|nairobi|mombasa'), 'ug': ('UGA', 'uganda|ouganda|kampala|jinja'), 'tz': ('TZA', 'tanzani[ae]|dar es salaam|zanzibar'), 'et': ('ETH', '[eé]thiopi[ae]|addis'),
 'eg': ('EGY', r'\b[eé]gypt[e]?\b|\bcairo\b|giza|alexandria, eg'), 'za': ('ZAF', 'south africa|afrique du sud|johannesburg|cape town|durban|pretoria'), 'mz': ('MOZ', 'mozambique|maputo'), 'zm': ('ZMB', 'zambi[ae]|lusaka'),
 'mw': ('MWI', 'malawi|lilongwe'), 'zw': ('ZWE', 'zimbabwe|harare'), 'ao': ('AGO', r'\bangola\b|luanda'), 'bw': ('BWA', 'botswana|gaborone'), 'na': ('NAM', 'namibi[ae]|windhoek'),
 'sl': ('SLE', 'sierra leone|freetown'), 'lr': ('LBR', 'liberia|monrovia'), 'gm': ('GMB', r'gambia\b|banjul'), 'mu': ('MUS', r'mauritius|(?<!saint[- ])\bmaurice\b|ebene'), 'ss': ('SSD', r'south sudan|\bjuba\b'), 'so': ('SOM', 'somalia|mogadishu'), 'cv': ('CPV', 'cabo verde|cap-vert')}
MOTIF = {k: re.compile(v[1], re.I) for k, v in PAYS.items()}; ISO3 = {v[0]: k for k, v in PAYS.items()}
FRANCO = set('ci sn bj cm tg ml bf ne gn ga cd cg mg km dj td cf bi'.split())

NON = re.compile(r"\b(?:stock (?:controller|clerk)|field (?:officer|sales|operations?|agent|force)|oficial de campo|officier de terrain|team leader|technicien(?:ne)?|technician|operator|op[eé]rateur|operatrice|driver|chauffeur|cashier|caissi|cleaner|waiter|waitress|serveu|commis|chef de (?:partie|rang)|barista|receptionist|r[eé]ceptionnist|attendant|guest|housekeep|steward|security (?:guard|officer|agent)|guard|gardien|vigile|nurse|infirmi|sales (?:agent|rep|executive|associate)|direct sales|agent|commerciaux? terrain|t[eé]l[eé]vend|telesales|customer (?:service|support|care|experience) (?:agent|rep|associate|officer)|assistante?|clerk|inspector|sampler|cook|cuisini|chef|bartender|barman|plumb|plomb|electric(?:ian|al)|[eé]lectricien|mechanic|m[eé]canicien|spa|therapist|intern|internship|stage|stagiaire|alternan|trainee|coordinat(?:or|eur|rice)|demi|front (?:desk|office)|reservations?|laborator|laboratory|laborantin|welder|soudeur|fitter|supervis(?:or|eur)|warehouse|magasinier|laundry|bellm|porter|butcher|engineer|ing[eé]nieur|developer|d[eé]veloppeu|software|night|kitchen|banquet|volunteer|b[eé]n[eé]vole|enqu[eê]teu|enumerator|animat(?:eur|rice)|superviseuse|housekeeping|artisan|apprenti\w*|runner|server|butler|sommelier|painter|commi|housekeeper|th[eé]rapeute|motorista|millwright|hygienist|formateur|r[eé]alisateur|recruiter|paralegal|representative|administrators?|admin|client support|(?:restaurant|duty|retail|site|store|shift|bar|outlet) manager|administrative officer|administration control officer|(?:cash|inventory|licen[cs]e|service support|relationship|safety|control) officer|field auditor|nest lead|fulfil\w*|maintenance|automation|technical support|talent community|express interest|agronomist|mineralogist|forwarder|storekeeper|cost? control(?:ler)?|secr[eé]taire|secretary)\b", re.I)
OUI = re.compile(r"\b(?:manager|director|directeur|directrice|head|lead|leader|chief|principal|senior|associate|associ[eé]e?|analyste?|specialist|sp[eé]cialiste|counsel|legal|juri\w+|finance|financ\w+|strateg\w+|strat[eé]gi\w+|product owner|partner|officer|consultante?|responsable|charg[eé]e?|auditor|auditeur|auditrice|accountant|comptable|controller|contr[oô]leu\w+|compliance|conformit[eé]|risk|risque|marketing|graduate|dipl[oô]m[eé]s|economist|[eé]conomiste|advisor|conseiller|gestionnaire|planner|business developer|chef de (?:projet|produit|mission|service|d[eé]partement)|daf|drh|dsi|banker|managers|leads|specialists|analysts|consultants|officers|cfo|coo|cto|ceo|vp|dgm|agm|expert|fiscaliste|scientist|professional|pharmacien|designer|account executive|superintend[ae]nt|tr[eé]sorerie|comptabilit[eé]|direction)\b", re.I)
# Intitulés d'encadrement ou de cadre qui contiennent un mot de la liste NON (« Assistant Manager », « Chef de projet »...)
FORT = re.compile(r"\bchef(?:fe)? (?:de (?:projets?|produits?|service|d[eé]partement|mission|division|agence|chantier)|comptable)\b|\bassistant (?:general |country |finance |hr |vice )?(?:manager|director|president)\b|\bbusiness developp?ers?\b|\b(?:general|corporate) (?:counsel|secretary)|secr[eé]taire g[eé]n[eé]ral|\b(?:information security|internal control) officer|contr[oô]le interne|\b(?:maintenance|warehouse|automation|electrical|front office|admin|hr admin|administration|software|engineering|customer (?:service|support|care|experience)|technical support|logistics|site|agent operations|agent liquidity|field operations|field service|coordination) (?:[\w&]+ )?(?:regional )?(?:manager|lead|director|head)s?\b|\b(?:head|director|vp|vice president) (?:of|,)|\b(?:responsable|directeur|directrice|country manager|general manager|program(?:me)? manager|project manager)\b|\bcoordinat(?:or|eur|rice)\b|(?<!technicien )\bing[eé]nieure?s?\b|\bengineers?\b|\bengineering\b|\barchitecte?s?\b|\b(?:software|backend|frontend|full[- ]?stack|bi|servicenow|sap)\b.*\bdeveloper|\bd[eé]veloppeu(?:r|se)\b|\bdata steward|\bteam leader (?:marketing|general ledger|finance)", re.I)
# Exclus même avec un titre d'encadrement : stages, cuisine, étages, conduite, exécution
DUR = re.compile(r"\b(?:intern|interns|internship|stage|stagiaires?|alternan\w*|apprenti\w*|trainee|learner|b[eé]n[eé]vole|volunteer|sous chef|chef de (?:partie|rang)|sushi|teppanyaki|bartender|butler|butcher|boucher|steward|driver|chauffeur|housekeep\w*|laundry|night manager|duty manager|(?:restaurant|bar|outlet|shift|store|retail) manager|guest relations?|reservations?|technicien\w*|technicians?|handyman|teacher|enseignante?|magasin|executive assistant|help ?desk|engineering (?:administrator|operator|painter))\b(?! steward)", re.I)
# offre réservée aux nationaux : affichée avec la mention, dans le texte de l'annonce ou dans l'intitulé
NATIONAUX = re.compile(r"only open to (?:citizens|nationals?\b)|(?:nationals?|citizens?) only|open to (?:\w+ ){1,3}nationals only|national candidates only|r[eé]serv[eé]e?s? aux (?:nationaux|ressortissants)|nationalit[eé] \w+ (?:exig|requis|obligatoire)|[eê]tre de nationalit[eé] \w+|must be an? (?:\w+ ){1,2}(?:national|citizen)\b|citizens of \w+ only", re.I)
NAT_TITRE = re.compile(r"\bnational position|\bnational consultanc|\bnational\(e\)|, NO[A-D]\b", re.I)
# ailleurs que dans une ONG ou à l'ONU, « National Customer Manager » décrit un périmètre, pas une nationalité
NAT_ONG = re.compile(r"^national(?:e|\(e\))? |\bnationale?s?(?:\(e\))? (?:expert|consultant|officer|professional)|(?:expert|consultant)e?(?:\(e\))?(?: \w+)? national\b", re.I)
DOUTE = re.compile(r"local (?:recruitment|hire|appointment)|recrutement local|currently based in|must (?:already )?(?:be based|reside) in|r[eé]sider d[eé]j[aà]", re.I)
METIERS = [('Direction générale', r'^general manager|country (?:director|manager)|directeur g[eé]n[eé]ral|directeur pays|director of country|managing director|program director|chief of staff|hotel manager|business unit director'),
 ('Commercial et marketing', r'business developp?er|account executive'), ('Ingénierie et technique', r'\bing[eé]nieur|\bengineer|architecte?\b|d[eé]veloppeu|developer(?!s? for)|devops|maintenance|travaux|g[eé]nie|electrical|m[eé]canique|mechanical|instrumentation|automation|power plant|chantier'), ('Commercial et marketing', r'account manager|key account|business developer'), ('Ressources humaines', r'\bhr\b|\brh\b|drh|human (?:resource|capital)|ressources humaines|\bpeople\b|\btalent|recrut|recruit|compensation|p&c|\bformation\b|learning|payroll|\bpaie\b'),
 ('Juridique et conformité', r'legal|juri|counsel|complian|conformit|\baml\b|regulatory|r[eé]glement|crime|government relations|fraud'),
 ('Finance et risque', r'financ|account|comptab|\btax|fiscal|treasury|tr[eé]sorer|audit|credit|cr[eé]dit|revenue assurance|banker|risk|risque|fp&a|invest|contr[oô]le de gestion|contr[oô]leur|controller|economist|[eé]conomiste|\bdaf\b|actuar'),
 ('Données et produit', r'data|donn[eé]es|product|produit|crm|analyst|\bit\b|digital|technolog|cyber|syst[eè]mes?|informati|\bdsi\b|programme deliv'),
 ('Commercial et marketing', r'sales|ventes?|market|commerc|growth|brand|marque|partnership|partenariat|retail|retention|revenue|merchant|seller|acquisition|social media|customer|client|business (?:partner|develop)|sustainab|expansion|communication'),
 ('Opérations et logistique', r'logisti|supply|operation|op[eé]ration|transit|procure|purchas|achat|acheteu|approvision|stock|warehouse|entrep[oô]t|transport|customs|demurrage|fleet|import|cargo|freight|magasin|raw material|pi[eè]ces|parts manager|qualit|qhse|hsse?|\bhse\b|safety|s[uû]ret|s[eé]curit|security|facilit|planner|planning|production|process|store|agence|branch|city manager|tunnel|mine\b|mining|contract manager'),
 # ce qui suit ne trie que les intitulés qu'aucune règle ci-dessus n'a reconnus
 ('Programmes, santé et éducation', r"m&e|meal|monitoring and eval|chief of party|humanitarian|human rights|disarmament|political|nutrition|\bhealth\b|sant[eé]\b|medical|m[eé]dica|pharmac|\bwash\b|protection|safeguard|sauvegarde|\bgrants?\b|subventions|[eé]ducati|\bschool\b|campus|primaire|curricul|biblioth|social development|social performance|community program"),
 ('Finance et risque', r'\bcfo\b|\bitts\b|\bfaas\b|recouvrement|collections|portefeuille|middle office|internal control|insurance|\bpayments\b|industry manager'),
 ('Ressources humaines', r'\brewards?\b|training officer'),
 ('Juridique et conformité', r'public policy'),
 ('Données et produit', r"applicati(?:f|ons?)\b|applicatifs|scrum|\bia\b|\bmis\b|tech lead|backend|technical project"),
 ('Ingénierie et technique', r"construction|b[aâ]timent|bureau d.[eé]tudes|reliability|m[eé]tallurg|heavy mobile|pre-strip|workshop|ftth|system tests|\bmines\b|asset extraction|environmental|\bdumps\b|unit[eé] d.intervention"),
 ('Commercial et marketing', r'relationship manager|segment manager|category manager|business manager|\bcasa\b|deposit|loyalty|broadband|smartphone|ecosystem|diaspora|core offers|printing|premium executive|designer'),
 ('Opérations et logistique', r"administrati|traceab|\btrains\b|inspection|service delivery|liquidity|shift leader|regional lead|responsable ville|locatif|realty|restauration|\brooms\b|agronomy|\bfield\b|site manager|backline"),
 ('Projets et expertise', r'.')]
# chez ces employeurs, un intitulé passe-partout (« Project Officer ») est un poste de programme
ONG = re.compile(r'Catholic Relief|Save the Children|Plan International|IMPACT Initiatives|Norwegian Refugee|Médecins Sans|Humanité & Inclusion|GiveDirectly|Management Sciences|AGRA$|IITA|^ONU$|UNESCO|PNUD|Expertise France|Enko Education|^PUR$|^PATH$|FHI 360|Fondation Gates|UNFPA')
SENIOR = re.compile(r'\bsenior\b|\bhead\b|\bdirector\b|\bdirect(?:eur|rice)\b|\bprincipal\b|\blead\b|\bchief\b', re.I)
INTERNE = re.compile(r"\binternal (?:applicant|candidate)|candidat\w*(?:\.e)?s? internes?|\((?:internal|internes?)\b(?! control)", re.I)
EXTERNE = re.compile(r"\s*\((?:external (?:applicants?|candidates?)|candidat\w*(?:\.e)?s? externes?|externes?|external)\)?\s*$", re.I)


def metier(t, e):
    f = next(k for k, m in METIERS if re.search(m, t, re.I))
    vague = f == 'Projets et expertise' or f == 'Opérations et logistique' and re.search(r'\bfield\b', t, re.I)
    return 'Programmes, santé et éducation' if vague and ONG.search(e) else f


def remettre_au_propre(off):
    """Applique les règles du jour aux offres déjà connues. Celles choisies à la main gardent leur fiche."""
    for k, v in list(off.items()):
        r = v['r']
        if INTERNE.search(r['t']): del off[k]; continue
        if r.get('s'): continue
        r['t'] = re.sub(r'\s*\($', '', EXTERNE.sub('', r['t']))
        if v['source'] != 'main' or r['f'] == 'Projets et expertise': r['f'] = metier(r['t'], r['e'])
        if SENIOR.search(r['t']): r['n'] = 'c'


def cle(u):
    p = urllib.parse.urlsplit(u); gh = re.search(r'gh_jid=(\d+)', p.query)
    if re.search(r'(?:breezy\.hr|workable\.com|applytojob\.com|recruitee\.com|myworkdayjobs\.com|sociumjob\.com)$', p.netloc): return p.netloc + '|' + p.path.rstrip('/').lower()  # identifiants non numériques
    n = [gh[1]] if gh else re.findall(r'[0-9a-f]{8}-[0-9a-f-]{27}|\d{5,}', p.path)
    return '.'.join(p.netloc.split('.')[-2:]) + '|' + (n[-1] if n else p.path.rstrip('/').lower())


def pays(lieu):
    out = []
    for seg in re.split(r'[;/|]', lieu):
        code = re.search(r'\b([A-Z]{2,3})\b\)?\s*(?:,\s*[\w -]*\d[\w -]*)?$', seg.strip())
        if code:
            k = ISO3.get(code[1]) or (code[1].lower() if code[1].lower() in PAYS else None)
            if k in ('ga', 'ne') and len(code[1]) == 2 and seg.strip(' ,') != code[1] and not MOTIF[k].search(seg): continue  # Géorgie et Nebraska, pas Gabon et Niger
            if k:
                out.append(k); continue
            if re.search(r',', seg) or len(seg.strip()) <= 3:
                if code[1] not in ('RDC', 'DRC'):
                    continue
        t = [k for k, m in MOTIF.items() if m.search(seg)]
        if 'cd' in t and 'cg' in t and not re.search('brazza|pointe', seg, re.I): t.remove('cg')
        out += t
    return list(dict.fromkeys(out))


GRANDES = r"\b(?:Abidjan|Dakar|Cotonou|Lom[eé]|Douala|Yaound[eé]|Bamako|Ouagadougou|Niamey|Conakry|Libreville|Kinshasa|Lubumbashi|Kolwezi|Brazzaville|Pointe-Noire|Antananarivo|Bujumbura|Kigali|Lagos|Abuja|Port Harcourt|Accra|Kumasi|Nairobi|Mombasa|Kampala|Dar es Salaam|Addis Ababa|Cairo|Johannesburg|Cape Town|Durban|Maputo|Lusaka|Harare|Lilongwe|Freetown|Monrovia|Banjul)\b"
VILLES = {'Lome': 'Lomé', 'Yaounde': 'Yaoundé', 'Dar Es Salaam': 'Dar es Salaam', 'Cairo': 'Le Caire', 'Cape Town': 'Le Cap', 'Addis Ababa': 'Addis-Abeba', 'Kolwazi': 'Kolwezi'}
def ville(lieu, codes):
    if len(codes) != 1:
        return ''
    lieu = re.sub(r'(?i)congo-(?:kinshasa|brazzaville)', 'Congo', lieu)
    connue = re.search(GRANDES, lieu, re.I)
    if connue: return VILLES.get(connue[0].title(), connue[0].title())
    v = re.split(r'[,;(]', lieu)[0].strip(' -')
    if re.fullmatch(r'[A-Z]{2,3}', v): return ''
    if v.isupper(): v = v.title()
    if not v or re.search(r'\d|remote|flexible|multiple|head office|\bhq\b|plant', v, re.I) or len(v) > 28 or re.fullmatch(r'[A-Z]{2,3}', v):
        return ''
    if re.search(r'^(?:c[oô]te|ivory|s[eé]n|b[eé]nin$|camero|togo$|mali$|burkina|niger|ghana|kenya|rwanda|uganda|tanzania|ethiopia|egypt|south afr|gabon$|madag|tchad$|chad$|guin|congo|angola$|namib|burundi$|democratic|drc|rdc|malawi$|mozamb|zambi[ae])', v, re.I):
        return ''
    if re.search(r'ivoire|ivory|s[eé]n[eé]gal|b[eé]nin(?! city)|camero|\btogo|\bmali$|burkina|gabon|congo|guin[eé]|madagascar|\bniger|ghana|kenya|rwanda|uganda|ouganda|tanzani|[eé]thiopi|[eé]gypt|south africa|afrique|africa|angola|mozambique|zambi|\btchad$|\bchad$|burundi|gambi|liberia|sierra leone|zimbabwe|namibi|botswana|sudan|somali|onsite|cement|central$|region', v, re.I): return ''
    return VILLES.get(v, v)


# intitulés tout en majuscules, souvent sans accents
FRANCAIS = re.compile(r"\b(?:de|des|du|et|la|le|charg|responsable|contr[oô]leur|directeur|delegue|comptable|adjoint)", re.I)
ACCENTS = [(r'(?i:charge)(?=(?:\(e\))? (?:d|s|p|c|g|m|hse|o))', 'chargé'), ('developpement', 'développement'), ('deploiement', 'déploiement'), ('(?i:controleur)', 'contrôleur'),
 ('(?i:delegue)', 'délégué'), ('conformite', 'conformité'), ('ethique', 'éthique'), ('qualite', 'qualité'), ('securite', 'sécurité'), ('surete', 'sûreté'), ('operation', 'opération'), ('aerien', 'aérien'),
 ('pieces', 'pièces'), ('strategi', 'stratégi'), ('general', 'général'), ('regional', 'régional'), ('tresorerie', 'trésorerie'), ('impl[ée]mantation', 'implémentation'), ('donnees', 'données')]


def titre(t):
    t = re.sub(r"\s*[-–]?\s*Jumia\s*[-–]?\s*\(?\s*Full Time\s*\)?|\s*\(?(?:Fixed-Term|full[- ]time|H/F|F/H|M/F|H/F/X)\)?|\s*[-–]\s*Full Time", '', t, flags=re.I)
    t = re.sub(r'^\w+\s*\(\d+\)\s*', '', t); t = re.sub(r'(?:\s*\(?\b[FH]/[FH]\b\)?)+$', '', t)
    t = re.sub(r'^[\d/-]+/?\s*GD-\w+/\s*|^SN - ', '', t); t = re.sub(r'\(e\)', '(e)', t)
    t = re.sub(r'\[open to (?:all|internal and external (?:applicant|candidate))[^\]]*\]|\(link for external[^)]*\)|^re-?advertis\w+\s*:|\(temporary job opening\)', '', t, flags=re.I)
    t = re.sub(r'\[\s*\]|,\s*NO-?[A-D]\s*$', '', t)  # crochets vidés, grade national de l'ONU
    t = re.sub(r'\s+,', ',', re.sub(r'[\s_]+', ' ', t)).strip(' -–,')
    t = re.sub(r'(?i)(charg[eé]) \(e\)', r'\1(e)', t)
    t = re.sub(r'(?<=[a-z])\.[A-Z][\w &-]+$', '', t)  # service répété après un point
    t = re.sub(r'\s*\($', '', EXTERNE.sub('', t))  # « (External Applicants) », parenthèse restée ouverte
    if not re.sub(r'\(e\)', '', t).isupper() or len(t) <= 6: return t
    t = t.capitalize()
    if FRANCAIS.search(t):
        for sans, avec in ACCENTS: t = re.sub(rf'\b{sans}', avec, t)
        t = t[0].upper() + t[1:]
    return re.sub(r'\b(?:p[1-7]|d[12]|ia|rh|it|hse|ai|kyc|aml|vip|bi|erp|b2b|qhse|pme)\b', lambda m: m[0].upper(), t)


def annees(txt):
    m = re.search(r"(\d{1,2})\s*(?:\+|ans|years?|à\s*\d+\s*ans|(?:-|to)\s*\d+\s*years?)[^.]{0,60}(?:exp[eé]rience)|(?:exp[eé]rience)[^.]{0,60}?(\d{1,2})\s*(?:\+|ans|years?)", txt or '', re.I)
    n = int(m[1] or m[2]) if m else None
    return n if n and n <= 20 else None


def limite_du_texte(t):
    m = re.search(r"(?:application deadline|closing date)\s*:?\s*(\d{1,2})(?:st|nd|rd|th)?\s+(\w{3})\w*\s+(20\d\d)", t or '', re.I)
    return L.jour(f'{m[1]} {m[2].title()} {m[3]}') if m else ''


def nationaux(o, nom):
    """Pays dont il faut la nationalité, et vrai si les résidents permanents sont aussi acceptés. ([], False) si l'offre est ouverte à tous."""
    t = o['titre']; m = NATIONAUX.search(t) or NATIONAUX.search(o['texte'])
    if not (m or o.get('national') or NAT_TITRE.search(t) or ONG.search(nom) and NAT_ONG.search(t)): return [], False
    suite = re.split(r'[.!]\s|application deadline|please note', m.string[m.start():m.end() + 300], flags=re.I)[0] if m and m.string == o['texte'] else ''
    cites = [k for k, x in MOTIF.items() if x.search(re.sub(r'\bniger\b(?=ian)', '', suite, flags=re.I))]
    if 'cd' in cites and 'cg' in cites and not re.search('brazzaville', suite, re.I): cites.remove('cg')  # « Democratic Republic of Congo »
    return cites or pays(o['lieu']), bool(re.search('permanent resident', suite, re.I))


def langue(txt):
    if len(txt or '') < 150:
        return None
    if len(re.findall(r'\b(?:les|des|vous|pour|dans|une|avec)\b', txt)) > len(re.findall(r'\b(?:the|and|with|you|for|our)\b', txt)):
        return 'f'
    for m in re.finditer(r'[^.;]{0,90}\bFrench\b[^.;]{0,70}', txt):
        if not re.search(r'advantage|\bplus\b|asset|desirable|preferred|or french|nice to have|beneficial', m[0], re.I):
            return 'f'
    return 'e'


def juge(o, auj):
    """Rend (verdict, raison). verdict : oui, doute, non."""
    t = titre(o['titre'])
    if INTERNE.search(o['titre']): return 'non', 'réservée aux candidats internes'
    if o['limite'] and o['limite'] < auj: return 'non', 'date limite passée'
    if o['publie'] and (dt.date.fromisoformat(auj) - dt.date.fromisoformat(o['publie'])).days > AGE_MAX: return 'non', 'trop ancienne'
    if re.search(r'open to (?:tier|affected|internal)|staff only|for internal applica|ouvert aux candidats internes', t, re.I) and not re.search('external (?:applicant|candidate)', t, re.I): return 'non', 'réservée aux candidats internes'
    if re.search(r'contrat national|local contract|\bG-?[2-7]\b', t, re.I): return 'non', 'recrutement local'
    if re.search(r'service consultant|sales and service advisor|client advisor|collections (?:specialist|associate)|relationship banker|store coordinator|claims coordinator|area business manager', t, re.I): return 'non', 'poste hors cible'
    fort = FORT.search(t)
    if DUR.search(t) and not re.search('data steward', t, re.I) or NON.search(t) and not fort: return 'non', 'poste hors cible'
    if not OUI.search(t) and not fort: return 'doute', 'intitulé ambigu'
    return 'oui', ''


def lire_source(s):
    try:
        l = L.LECTEURS[s['type']](s)
        for o in l:  # filiale nommée d'après son pays, quand le lieu ne suffit pas
            if o.get('entite') and not pays(o['lieu']) and pays(o['entite']): o['lieu'] += ' ; ' + o['entite']
        return s, l, ''
    except Exception as e:
        return s, None, f'{type(e).__name__} : {str(e)[:90]}'


def lire_detail(o):
    if o['texte'] or not o.get('detail'): return o
    try:
        t = L.lire(o['detail'], essais=2)
        if '/wday/cxs/' in o['detail']:
            j = json.loads(t)['jobPostingInfo']; o['lieu'] = ' ; '.join([j.get('location') or '', (j.get('country') or {}).get('descriptor') or ''] + (j.get('additionalLocations') or [])) or o['lieu']; t = j.get('jobDescription') or ''; o['limite'] = L.jour(j.get('endDate')); o['publie'] = L.jour(j.get('startDate')) or o['publie']
        fj = L.fiche_json(t)
        if fj.get('description'): t = fj['description']
        elif t.lstrip().startswith('<'):
            t = re.sub(r'(?s)<(script|style)[^>]*>.*?</\1>', ' ', t); i = max(t.find('class="jobdescription'), t.find('itemprop="description'))
            t = t[i:i + 40000] if i > 0 else t
        t = L.brut(t); i = t.find('Description du poste') if 'talent-soft' in o['detail'] else -1
        o['texte'] = t[i:] if i > 0 else t
        if not o['limite'] and fj.get('validThrough'): o['limite'] = L.jour(fj['validThrough'])
    except Exception:
        pass
    return o


NOMS = {"BANQUE NATIONALE D'INVESTISSEMENT (BNI)": "BNI Côte d'Ivoire", 'Societe Ivoirienne de Banque': 'Société Ivoirienne de Banque', 'Laiterie Du Berger SA': 'La Laiterie du Berger', 'MTN CI': 'MTN', 'DigiPay Congo SA': 'DigiPay Congo',
        'Médecins Sans Frontières (Abidjan)': 'Médecins Sans Frontières', 'Baobab CI': 'Baobab', "EY Côte d'Ivoire": 'EY', 'Orange Mali': 'Orange', 'BANQUE ISLAMIQUE DU SENEGAL': 'Banque Islamique du Sénégal', 'LAGARDERE TRAVEL RETAIL SENEGAL': 'Lagardère Travel Retail Sénégal'}


def fiche(o, nom, auj):
    nom = NOMS.get(nom, nom)
    t = titre(o['titre']); c = pays(o['lieu']); n = annees(o['texte'])
    senior = re.search(r'senior|head|director|direct(?:eur|rice)|principal|\blead\b|chief|manager|responsable', t, re.I)
    r = dict(t=t, e=nom, v=ville(o['lieu'], c), c=c, f=metier(t, nom), n='c' if (True if SENIOR.search(t) or re.search(r'\bP-?[3-7]\b|\bD-?[12]\b', t) else n >= 5 if n else senior) else 'j', d=o['publie'] or auj, u=o['url'])
    if not o['publie']: r['i'] = 1  # date de publication inconnue : la page n'affiche pas « publiée aujourd'hui »
    if o['limite']: r['l'] = o['limite']
    g = langue(o['texte'])
    if g: r['g'] = g
    q, p = nationaux(o, nom)
    if q: r['r'] = q
    if p: r['p'] = 1
    return r


# phrases d'une annonce fermée dont la page s'ouvre quand même
FERMEE = re.compile(r"no longer (?:available|accepting applications|open|posted|active)|(?:position|job|vacancy|posting|role) (?:has been|is|was) (?:filled|closed|expired|removed)|job (?:posting )?(?:has )?expired|n.est plus (?:disponible|en ligne|ouverte?|d.actualit[eé])|(?:offre|annonce|poste) (?:a [eé]t[eé] |est )?(?:pourvue?|expir[eé]e?|cl[oô]tur[eé]e?|ferm[eé]e?)\b", re.I)


def page_fermee(u):
    """Vrai seulement si l'employeur dit que l'offre est fermée ou introuvable. Site bloqué, en panne ou pas clair : faux."""
    p = urllib.parse.urlsplit(u); h = p.netloc; api = u.replace(' ', '%20'); oracle = False
    if 'myworkdayjobs.com' in h:
        c = [x for x in p.path.split('/') if x and not re.fullmatch(r'[a-z]{2}-[A-Z]{2}', x)]
        api = f"https://{h}/wday/cxs/{h.split('.')[0]}/{'/'.join(c)}"
    elif 'oraclecloud.com' in h and (m := re.search(r'/sites/([^/]+)/job/(\w+)', p.path)):
        oracle = True; api = f'https://{h}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id=%22{m[2]}%22,siteNumber={m[1]}'
    elif 'greenhouse.io' in h and (m := re.search(r'/([^/]+)/jobs/(\d+)', p.path)):
        api = f"https://boards-api.{'eu.' if '.eu.' in h else ''}greenhouse.io/v1/boards/{m[1]}/jobs/{m[2]}"
    try: t = L.lire(api, essais=2)
    except urllib.error.HTTPError as e:
        if e.code in (404, 410): return True
        return 'myworkdayjobs.com' in h and e.code == 403 and '"S22"' in e.read().decode('utf-8', 'replace')  # réponse de Workday pour une offre retirée
    except Exception: return False
    if oracle:
        try: return json.loads(t).get('items') == []
        except ValueError: return False
    if api != u.replace(' ', '%20'): return False  # l'employeur a renvoyé la fiche de l'offre
    t = re.sub(r'(?s)<(script|style|template|noscript)\b.*?</\1>|<!--.*?-->', ' ', t)
    return bool(FERMEE.search(html.unescape(re.sub(r'(?s)<[^>]+>', ' ', t))))


def mettre_a_jour(etat, sources, lues, auj, details=lire_detail, fermee=page_fermee):
    """Rend (etat, journal, alertes). Aucune écriture ici : testable hors ligne.
    Une offre absente de la liste de l'employeur est retirée le jour même, et revient seule si elle y réapparaît.
    Si le site entier ne répond pas, ses offres restent en ligne."""
    off = etat.setdefault('offres', {}); src = etat.setdefault('sources', {})
    J = dict(ajout=[], retrait=[], doute=[], ecart=collections.Counter()); A = []; vivantes = set(); saines = set(); disparues = set()
    for s, brutes, erreur in lues:
        nom = s['nom']; m = src.setdefault(nom, dict(nb=0, echecs=0)); siennes = [k for k, v in off.items() if v['source'] == nom]
        if brutes is None or not brutes and (m['nb'] or siennes):
            m['echecs'] += 1
            if m['echecs'] == 2 or m['echecs'] % 7 == 0: A.append(f"{nom} : {erreur or 'liste vide'}, {m['echecs']} jours de suite. Offres de la veille conservées.")
            J['ecart'][f'{nom} non lu'] += 1; continue
        if m['nb'] >= 4 and len(brutes) < m['nb'] * .5: A.append(f"{nom} : {len(brutes)} offres lues au lieu de {m['nb']} la veille. Les absentes sont retirées, à vérifier.")
        m['echecs'] = 0
        afr = {cle(o['url']): o for o in brutes if pays(o['lieu'])}
        if len(afr) < len({o['url'] for o in brutes if pays(o['lieu'])}):
            A.append(f"{nom} : des offres différentes ont le même identifiant. Offres de la veille conservées."); vivantes |= set(siennes); continue
        m['nb'] = len(brutes); m.pop('gel', None); saines.add(nom); vivantes |= set(afr)
        disparues |= set(siennes) - {cle(o['url']) for o in brutes}  # toute la liste : une fiche illisible ce jour-là n'est pas une offre disparue
        neuves = []
        for k, o in afr.items():
            if k in off:
                if o['limite']: off[k]['r']['l'] = o['limite']
                continue
            v, r = juge(o, auj)
            if v == 'non': J['ecart'][r] += 1
            elif v == 'doute': J['doute'].append((nom, titre(o['titre']), o['lieu'][:40], r, o['url']))
            else: neuves.append((k, o))
        with cf.ThreadPoolExecutor(4) as e:
            list(e.map(lambda x: details(x[1]), neuves))
        for k, o in neuves:
            if not o['limite']: o['limite'] = limite_du_texte(o['texte'])
            if o['limite'] and o['limite'] < auj: J['ecart']['date limite passée'] += 1; continue
            if DOUTE.search(o['texte']): J['doute'].append((nom, titre(o['titre']), o['lieu'][:40], 'recrutement local possible', o['url'])); continue
            off[k] = dict(source=nom, r=fiche(o, o.get('employeur') or nom, auj), depuis=auj); J['ajout'].append(off[k]['r'])
    # les offres choisies à la main ne reviendraient pas seules : on ouvre leur page
    main_ = [k for k, v in off.items() if v['source'] == 'main' and k not in vivantes]
    with cf.ThreadPoolExecutor(6) as e: disparues |= {k for k, f in zip(main_, e.map(lambda k: fermee(off[k]['r']['u']), main_)) if f}
    for k, v in list(off.items()):
        r = v['r']; raison = ''; v.pop('manque', None)
        age = (dt.date.fromisoformat(auj) - dt.date.fromisoformat(r['d'])).days
        if r.get('l') and r['l'] < auj: raison = 'date limite passée'
        elif k in disparues: raison = "retirée par l'employeur"
        elif v['source'] != 'main' and age > AGE_MAX: raison = 'trop ancienne'
        elif v['source'] == 'main' and not r.get('l') and age > AGE_MANUEL and k not in vivantes: raison = 'ajoutée à la main il y a plus de 45 jours'
        if raison: del off[k]; J['retrait'].append((r, raison))
    return etat, J, A, vivantes


def selection(etat, sources):
    plaf = {s['nom']: s.get('plafond', PLAFOND) for s in sources}; par = collections.defaultdict(list); out = []
    for v in etat['offres'].values():
        (out if v['source'] == 'main' else par[(v['source'], v['r']['e'])]).append(v['r'])
    coupees = {}
    deja = {(r['e'], r['t'].lower()) for r in out}
    for k, l in par.items():  # même poste publié plusieurs fois pour le même pays : une seule fiche
        l.sort(key=lambda r: r['d'], reverse=True); vus = set(); par[k] = [r for r in l if (r['e'], r['t'].lower()) not in deja and not ((x := (r['t'].lower(), tuple(sorted(r['c'])))) in vus or vus.add(x))]
    for (nom, _), l in par.items():
        l.sort(key=lambda r: r['d'], reverse=True); l.sort(key=lambda r: not (FRANCO & set(r['c'])))
        reservees = [r for r in l if r.get('r')]; l = [r for r in l if not r.get('r')]; out += reservees  # affichées toutes, sans prendre la place des offres ouvertes à tous
        out += l[:plaf.get(nom, PLAFOND)]
        if len(l) > plaf.get(nom, PLAFOND): coupees[nom] = coupees.get(nom, 0) + len(l) - plaf.get(nom, PLAFOND)
    # à date égale, on alterne les employeurs pour ne pas en aligner dix de suite
    out.sort(key=lambda r: r['d'], reverse=True); rang = collections.Counter(); ordre = {}
    for r in out: ordre[r['u']] = rang[(r['d'], r['e'])]; rang[(r['d'], r['e'])] += 1
    out.sort(key=lambda r: ordre[r['u']]); out.sort(key=lambda r: r['d'], reverse=True); out.sort(key=lambda r: -r.get('s', 0))
    return out, coupees


def controler(liste, avant):
    E = []
    if len(liste) < 20: E.append(f'seulement {len(liste)} offres')
    if avant and len(liste) < avant * .6: E.append(f'{len(liste)} offres contre {avant} la veille')
    if len({r['u'] for r in liste}) != len(liste): E.append('liens en double')
    for r in liste:
        if not (r['t'] and r['e'] and r['c'] and r['u'].startswith('https://') and r['n'] in 'jc' and set(r['c']) <= set(PAYS)): E.append(f"offre mal formée : {r['t'][:40]}"); break
        dt.date.fromisoformat(r['d'])
    return E


def completer_employeurs(liste, lues, ecrire):
    """Ajoute les nouveaux employeurs à la page. Leur logo est repris de l'annonce quand elle en donne un."""
    f = RACINE / 'jobs' / 'employeurs.json'; em = json.loads(f.read_text()); logos = {}
    for _, b, _ in lues:
        for o in b or []:
            if o.get('logo'): logos[NOMS.get(o.get('employeur'), o.get('employeur'))] = o['logo']
    for e in sorted({r['e'] for r in liste}):
        if em.get(e, {}).get('l'): continue
        em.setdefault(e, dict(l='', p=''))
        if e in logos and ecrire:
            try:
                d = L.urllib.request.urlopen(L.urllib.request.Request(logos[e], headers=L.UA), timeout=20).read(500001)
                ext = 'png' if d[:4] == b'\x89PNG' else 'jpg' if d[:2] == b'\xff\xd8' else 'webp' if d[8:12] == b'WEBP' else ''
                if ext and len(d) <= 500000:
                    n = 'auto-' + re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFD', e).encode('ascii', 'ignore').decode().lower()).strip('-') + '.' + ext
                    (RACINE / 'jobs' / 'logos' / n).write_bytes(d); em[e]['l'] = n
            except Exception: pass
    if ecrire: f.write_text(json.dumps(em, ensure_ascii=False, indent=0))
    return sorted(e for e in {r['e'] for r in liste} if not em[e]['l'])


def main(mode):
    auj = os.environ.get('DATE_TEST') or dt.date.today().isoformat(); sources = json.loads((ICI / 'sources.json').read_text())
    fe = ICI / 'etat.json'; pub = RACINE / 'jobs' / 'jobs.json'
    etat = json.loads(fe.read_text()) if fe.exists() else {'offres': {}, 'sources': {}, 'total': 0}
    for r in json.loads(pub.read_text()):  # offres ajoutées à la main sur la page
        if r.get('s'): etat['offres'].setdefault(cle(r['u']), dict(source='main', r=r, depuis=auj))
    remettre_au_propre(etat['offres'])
    with cf.ThreadPoolExecutor(8) as e: lues = list(e.map(lire_source, sources))
    # une offre choisie à la main garde sa fiche, même si le robot la voit aussi
    etat, J, A, viv = mettre_a_jour(etat, sources, lues, auj)
    liste, coupees = selection(etat, sources); err = controler(liste, etat.get('total', 0))
    if err: A.append('Publication bloquée : ' + ' ; '.join(err) + '. La page de la veille reste en ligne.')
    essai = ICI / 'essai'; essai.mkdir(exist_ok=True); nus = completer_employeurs(liste, lues, mode == 'publier' and not err)
    fr = sum(bool(FRANCO & set(r['c'])) for r in liste); lig = lambda r: f"- {r['t']}, **{r['e']}** ({r['v'] + ', ' if r['v'] else ''}{'/'.join(r['c'])}) [lien]({r['u']})"
    R = [f'# Robot Dara Jobs, {auj} ({mode})', '', f"**{len(liste)} offres, dont {fr} en Afrique francophone.** Ajoutées : {len(J['ajout'])}. Retirées : {len(J['retrait'])}. À trancher : {len(J['doute'])}.", '', '## Alertes', *([f'- {a}' for a in A] or ['Aucune.']),
         '', '## Sources', *[f"- {s['nom']} : {'non lu, ' + e if b is None else str(len(b)) + ' lues, ' + str(sum(bool(pays(o['lieu'])) for o in b)) + ' dans la zone, ' + str(sum(v['source'] == s['nom'] for v in etat['offres'].values())) + ' retenues' + (', ' + str(coupees[s['nom']]) + ' au-delà du plafond' if s['nom'] in coupees else '')}" for s, b, e in lues],
         '', '## Logos à ajouter', ', '.join(nus) or 'Aucun.', '', '## Ajoutées', *([lig(r) for r in J['ajout']] or ['Aucune.']), '', '## Retirées', *([lig(r) + f' : {x}' for r, x in J['retrait']] or ['Aucune.']),
         '', '## À trancher', *([f'- {t}, **{n}** ({l}) : {x} [lien]({u})' for n, t, l, x, u in J['doute']] or ['Aucune.']), '', '## Écartées', *[f'- {k} : {v}' for k, v in J['ecart'].most_common()]]
    (essai / 'rapport.md').write_text('\n'.join(R) + '\n'); (essai / 'jobs.json').write_text(json.dumps(liste, ensure_ascii=False, indent=0))
    (ICI / 'alertes.md').write_text('\n'.join(f'- {a}' for a in A))
    if not err:
        etat['total'] = len(liste)
        if mode == 'publier':
            tmp = pub.with_suffix('.tmp'); tmp.write_text(json.dumps(liste, ensure_ascii=False, indent=0)); json.loads(tmp.read_text()); tmp.replace(pub)
    fe.write_text(json.dumps(etat, ensure_ascii=False, indent=0))
    print(R[2]); [print('ALERTE', a) for a in A]
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'essai'))
