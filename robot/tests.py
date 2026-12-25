"""Pannes simulées, sans réseau. python robot/tests.py"""
import copy, robot as B
S = [{'nom': 'X', 'type': 'x'}]
def of(i, titre='Finance Manager', lieu="Abidjan, CI", **k):
    return {**dict(titre=titre, lieu=lieu, url=f'https://jobs.x.com/job/a/{10000 + i}/', publie='2027-01-04', limite='', texte='texte'), **k}
def jour(e, brutes, d, err=''):
    e, J, A, _ = B.mettre_a_jour(e, S, [(S[0], copy.deepcopy(brutes), err)], d, details=lambda o: o); return e, J, A
def neuf(n=10): return jour({}, [of(i) for i in range(n)], '2027-01-05')[0]
n = lambda e: len(e['offres']); ok = 0
def verifie(nom, c):
    global ok
    print('OK ' if c else 'ÉCHEC', nom); ok += bool(c); assert c, nom

e = neuf(); verifie('10 offres ajoutées', n(e) == 10)
e, J, A = jour(e, None, '2027-01-06', 'HTTPError 500'); verifie('site en panne : rien ne bouge, pas d\'alerte le 1er jour', n(e) == 10 and not A)
e, J, A = jour(e, None, '2027-01-07', 'HTTPError 500'); verifie('2e jour de panne : alerte', n(e) == 10 and len(A) == 1)
e = neuf(); e, J, A = jour(e, [], '2027-01-06'); verifie('liste vide : rien ne bouge', n(e) == 10)
e = neuf(); e, J, A = jour(e, [of(i) for i in range(6)], '2027-01-06'); verifie('4 disparues sur 10 : retirées le jour même, sans alerte', n(e) == 6 and not A)
e, J, A = jour(e, [of(i) for i in range(10)], '2027-01-07'); verifie('elles reviennent : remises toutes seules', n(e) == 10 and len(J['ajout']) == 4)
e, J, A = jour(e, [of(i) for i in range(3)], '2027-01-08'); verifie('plus de la moitié disparaît : retirées, avec une alerte', n(e) == 3 and len(A) == 1)
e, J, A = jour(e, [of(i) for i in range(3)], '2027-01-09'); verifie('   une seule alerte', n(e) == 3 and not A)
def main_(f, l=''):
    e = {'offres': {'m': dict(source='main', r=dict(t='a', e='Z', c=['ci'], u='https://z.com/1', n='c', d='2026-12-20', l=l, s=1), depuis='2026-12-20')}}
    return B.mettre_a_jour(e, [], [], '2027-01-05', fermee=lambda u: f)[0]
verifie('à la main, page fermée : retirée le jour même', n(main_(True)) == 0); verifie('à la main, ouverte ou bloquée : gardée', n(main_(False)) == 1); verifie('à la main, date limite passée : retirée', n(main_(False, '2027-01-04')) == 0)
import urllib.error, io
def ferme(rep, u='https://z.com/1'):
    def f(x, essais=3):
        if isinstance(rep, tuple): raise urllib.error.HTTPError(x, rep[0], '', {}, io.BytesIO(rep[1].encode()))
        return rep
    vrai, B.L.lire = B.L.lire, f
    try: return B.page_fermee(u)
    finally: B.L.lire = vrai
W = 'https://x.wd1.myworkdayjobs.com/Ext/job/Abidjan/Analyst_R1'; O = 'https://x.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/job/12'
for nom, rep, u, att in [('introuvable', (404, ''), 'https://z.com/1', True), ('bloquée', (403, 'Access Denied'), 'https://z.com/1', False), ('trop de demandes', (429, ''), 'https://z.com/1', False), ('« no longer accepting applications »', '<p>We are no longer accepting applications</p>', 'https://z.com/1', True), ('phrase cachée dans le code', '<script>"job is no longer available"</script><p>Apply</p>', 'https://z.com/1', False), ('ouverte', '<h1>Finance Manager</h1>', 'https://z.com/1', False), ('Workday retirée', (403, '{"errorCode":"S22"}'), W, True), ('Workday bloqué', (403, ''), W, False), ('Oracle retirée', '{"items":[]}', O, True), ('Oracle ouverte', '{"items":[{"Id":"12"}]}', O, False)]:
    verifie(f'page {nom} : {"fermée" if att else "gardée"}', ferme(rep, u) is att)
e = jour({}, [of(1, limite='2027-01-05')], '2027-01-05')[0]; verifie('date limite du jour : encore visible', n(e) == 1); e = jour(e, [of(1, limite='2027-01-05')], '2027-01-06')[0]; verifie('date limite passée : retirée', n(e) == 0)
e, J, A = jour({}, [of(1, texte='This role is only open to citizens or permanent residents of Kenya'), of(2, titre='Chauffeur'), of(3, lieu='Casablanca, MA'), of(4, titre='Paralegalisation X'), of(5)], '2027-01-05'); verifie('tri : nationaux, exécution et Maroc écartés, ambigu mis de côté', n(e) == 1 and len(J['doute']) == 1)
e, J, A = jour({}, [of(1), of(1, url='https://jobs.x.com/autre/10001/')], '2027-01-05'); verifie('identifiants confondus : rien ajouté, alerte', n(e) == 0 and A)
L = [dict(t='a', e='X', c=['ci'], u=f'https://x/{i}', n='c', d='2027-01-01') for i in range(30)]
verifie('liste saine acceptée', not B.controler(L, 30)); verifie('chute de moitié bloquée', B.controler(L, 100)); verifie('liste trop courte bloquée', B.controler(L[:5], 0)); verifie('double bloqué', B.controler(L + L[:1], 30)); verifie('fiche cassée bloquée', B.controler([{**L[0], 'c': []}] + L[1:], 30))
for l, c in {'Democratic Republic of Congo': ['cd'], 'Brazzaville, Congo': ['cg'], 'Niamey, Niger': ['ne'], 'Lagos, Nigeria': ['ng'], 'Gaffney, SC, US, 29341': [], 'Abidjan, CI, 01 BP 1045': ['ci'], 'Conakry, GIN': ['gn'], 'Port Moresby, Papua New Guinea': [], 'Benin City, Nigeria': ['ng'], ', MG': ['mg'], 'Tunis, TN': [], 'Atlanta, GA': [], 'Omaha, NE': [], 'Libreville, GA': ['ga'], ', GA': ['ga']}.items(): verifie(f'lieu « {l} »', B.pays(l) == c)
for l, attendu in {'oui': ['Assistant Manager, Sales Data Intelligence', 'Chef de projet Génie Civil', 'Chef comptable', 'Assistant Finance Manager', 'Responsable Maintenance', 'Ingénieur topographe F/H', 'Directeur Juridique et Secrétaire Général', 'Internal Control Officer', 'Business Developer', 'Key account managers', 'CFO', 'Comptable'],
                   'non': ['Executive Assistant for General Manager', 'Stagiaire contrôleur travaux', 'Senior Sous Chef - Hot', 'Chef de partie', 'Head Driver', 'Restaurant Manager', 'Engineering Painter', 'Maintenance Technician', 'Alternance Contrôle de Gestion', 'Marketing Intern', 'Relationship Officer, Oyo', 'Assistant de direction', 'National Finance Associate-G6', 'Spécialiste National(e) en Changement Climatique', 'Security Analyst [Open to internal and external Tier 1]']}.items():
    for x in attendu: verifie(f'tri {l} : « {x} »', B.juge(dict(titre=x, limite='', publie=''), '2027-01-01')[0] == l)
for x in ['Data Analyst (Internal Applicants)', 'Responsable de Recherche, Goma (Candidats Internes)', 'Research Officer (internal A']: verifie(f'interne écarté : « {x} »', B.juge(dict(titre=x, limite='', publie=''), '2027-01-01')[0] == 'non')
for x, y in {'Research Officer, Juba (External Applicants)': 'Research Officer, Juba', 'Expert.e Achats, Sénégal (': 'Expert.e Achats, Sénégal', 'Analyst (Cape Town)': 'Analyst (Cape Town)'}.items(): verifie(f'titre nettoyé : « {x} »', B.titre(x) == y)
for (t, e), f in {('Project Officer', 'Catholic Relief Services'): 'Programmes, santé et éducation', ('Project Manager', 'Engie'): 'Projets et expertise', ('Finance Manager', 'UNESCO'): 'Finance et risque', ('Internal Control Officer', 'Moniepoint'): 'Finance et risque', ('Ingénieur civil', 'AGL'): 'Ingénierie et technique'}.items(): verifie(f'métier : {t}, {e}', B.metier(t, e) == f)
for t, n_ in {'Senior Growth Analyst': 'c', 'Head of Performance Marketing': 'c', 'Growth Analyst': 'j'}.items(): verifie(f'niveau : {t}', B.fiche(of(1, titre=t, texte='2 years of experience'), 'X', '2027-01-05')['n'] == n_)
import ajouter as A
def ot(**k): return {**dict(t='Finance Manager', e='VINCI Construction', v='Abidjan', c=['ci'], n='c', u='https://jobs.vinci.com/en/job/-/-/1440/47884268928', l='', x=''), **k}
def base(): return {'offres': {B.cle(ot()['u']): dict(source='VINCI', r=ot(d='2027-01-04', f='Finance et risque'))}}
def verdict(**k): return A.cherche(ot(**k), base()['offres'])[0]
AUTRE = 'https://autre.com/annonce/finance-manager'
verifie('ajout : même lien, déjà en ligne', verdict(t='Titre différent') == 'deja')
verifie('ajout : même poste, autre lien, déjà en ligne', verdict(u=AUTRE, t='FINANCE MANAGER') == 'deja')
verifie('ajout : même poste, nom court de l\'employeur, déjà en ligne', verdict(u=AUTRE, e='Vinci') == 'deja')
verifie('ajout : intitulé proche, à trancher', verdict(u=AUTRE, t='Finance Manager West Africa') == 'doute')
verifie('ajout : autre pays, nouvelle', verdict(u=AUTRE, c=['sn'], v='Dakar') == 'neuve')
verifie('ajout : autre employeur, nouvelle', verdict(u=AUTRE, e='Nestlé') == 'neuve')
verifie('ajout : autre poste, nouvelle', verdict(u=AUTRE, t='Responsable juridique') == 'neuve')
e = base(); R = A.traiter([ot(post=True), ot(u=AUTRE, e='Nestlé', post=True), ot(u=AUTRE + '-bis', e='Nestlé')], e, '2027-01-05')
verifie('ajout : une seule fiche par offre, même dans une même liste', [x['verdict'] for x in R] == ['deja', 'neuve', 'deja'] and len(e['offres']) == 2)
verifie('ajout : offre du post marquée Sélection Dara', all(v['r'].get('s') == 1 and v['source'] == 'main' for v in e['offres'].values()))
print(ok, 'contrôles réussis')
