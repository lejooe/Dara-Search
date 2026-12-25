"""Ajoute à la page les offres trouvées à la main (skill /dara-offres), sans créer de doublon.
Usage : python robot/ajouter.py [verifier|publier|controler] offres.json
verifier  : dit pour chaque offre si elle est déjà sur la page, et donne son lien court. N'écrit rien.
publier   : ajoute les absentes à robot/etat.json et jobs/jobs.json (à enregistrer ensuite avec git).
controler : après la mise en ligne, vérifie que chaque lien court du post ouvre bien une offre sur le site.

offres.json : liste de {"t": intitulé, "e": employeur, "v": ville, "c": ["ci"], "n": "j" ou "c", "u": lien de l'employeur,
 "l": date limite AAAA-MM-JJ ou "", "x": expérience ou "", "g": "f" si français demandé (facultatif), "r": ["td"] si l'offre est réservée aux ressortissants de ces pays (facultatif), "post": true si l'offre est dans le post,
 "decision": facultatif, après lecture d'un cas « à trancher » : "nouvelle", ou le lien employeur de l'offre déjà en ligne}"""
import datetime as dt, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import robot as B

COURT = 'https://jobs.dara-advisory.com/?o='
ALIAS = {'bad': 'banque africaine de developpement', 'afdb': 'banque africaine de developpement', 'african development bank': 'banque africaine de developpement',
 'world bank': 'banque mondiale', 'world bank group': 'banque mondiale', 'the world bank group': 'banque mondiale', 'ifc': 'banque mondiale', 'ifc banque mondiale': 'banque mondiale', 'ebrd': 'berd', 'undp': 'pnud', 'un': 'onu', 'united nations': 'onu', 'sib': 'societe ivoirienne de banque', 'crs': 'catholic relief services', 'msf': 'medecins sans frontieres'}
VIDES = set('de du des la le les et en a au aux d l of the and for in to h f m e groupe group sa ltd limited plc'.split())
PARTAGES = re.compile(r'(?:greenhouse\.io|lever\.co|ashbyhq\.com|workable\.com|breezy\.hr|smartrecruiters\.com|sociumjob\.com|recruitee\.com|applytojob\.com|bamboohr\.com|linkedin\.com|lnkd\.in|myworkdayjobs\.com|oraclecloud\.com|teamtailor\.com)$')


def code(u):
    """Code court d'une offre, calculé sur son lien. Le même calcul existe dans candidats/index.html (fonction « code »)."""
    h = 2166136261; b = u.encode('utf-16-le')
    for i in range(0, len(b), 2): h = ((h ^ (b[i] | b[i + 1] << 8)) * 16777619) & 0xffffffff
    s = ''
    while h: h, r = divmod(h, 36); s = '0123456789abcdefghijklmnopqrstuvwxyz'[r] + s
    return s or '0'


def norme(s): return re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFKD', s.lower()).encode('ascii', 'ignore').decode()).strip()
def mots(s): return {m.rstrip('s') for m in norme(s).split() if m not in VIDES}
def employeur(e): return mots(ALIAS.get(norme(e), e))
def site(u): return '.'.join(urllib.parse.urlsplit(u).netloc.split('.')[-2:])


def meme_employeur(a, b):
    x, y = employeur(a['e']), employeur(b['e'])
    return bool(x and y and (x <= y or y <= x)) or site(a['u']) == site(b['u']) and not PARTAGES.search(site(a['u']))


def cherche(o, off):
    """Rend (verdict, clé) : 'deja' = même offre sans doute possible, 'doute' = très proche, à lire, 'neuve'."""
    k = B.cle(o['u'])
    if k in off: return 'deja', k
    doute = None
    for k2, v in off.items():
        r = v['r']
        if r['u'].rstrip('/') == o['u'].rstrip('/'): return 'deja', k2
        if not set(o['c']) & set(r['c']) or not meme_employeur(o, r): continue
        villes = norme(o.get('v') or ''), norme(r.get('v') or ''); autre_ville = all(villes) and villes[0] != villes[1]
        if norme(o['t']) == norme(r['t']) and not autre_ville: return 'deja', k2
        a, b = mots(o['t']), mots(r['t'])
        if a and b and len(a & b) / len(a | b) >= .5 or a and b and min(len(a), len(b)) > 1 and (a <= b or b <= a): doute = doute or k2
    return ('doute', doute) if doute else ('neuve', k)


def traiter(offres, etat, auj):
    off = etat['offres']; R = []
    for o in offres:
        assert o['t'] and o['e'] and o['c'] and set(o['c']) <= set(B.PAYS) and o['n'] in 'jc' and o['u'].startswith('https://'), f"offre mal formée : {o.get('t')}"
        v, k = cherche(o, off); d = o.get('decision')
        if v == 'doute' and d == 'nouvelle': v, k = 'neuve', B.cle(o['u'])
        elif v == 'doute' and d: v, k = 'deja', next(k2 for k2, x in off.items() if x['r']['u'] == d)
        if v == 'neuve':
            r = dict(t=o['t'], e=o['e'], v=o.get('v') or '', c=o['c'], f=o.get('f') or B.metier(o['t'], o['e']), n=o['n'], d=auj, l=o.get('l') or '', x=o.get('x') or '', u=o['u'])
            if o.get('g'): r['g'] = o['g']
            if o.get('r'): r['r'] = o['r']
            off[k] = dict(source='main', r=r, depuis=auj)
        if v != 'doute' and o.get('post'):  # dans le post : « Sélection Dara », et jamais coupée par le plafond par employeur
            off[k]['r']['s'] = 1; off[k]['source'] = 'main'
        r = off[k]['r']; R.append(dict(verdict=v, offre=f"{o['t']}, {o['e']}", lien=COURT + code(r['u']) if v != 'doute' else '', post=bool(o.get('post')), en_ligne=f"{r['t']}, {r['e']} ({r['v'] or '/'.join(r['c'])}) {r['u']}" if v != 'neuve' else ''))
    return R


def main(mode, fichier):
    offres = json.loads(Path(fichier).read_text()); fe = B.ICI / 'etat.json'; pub = B.RACINE / 'jobs' / 'jobs.json'
    etat = json.loads(fe.read_text()); auj = dt.date.today().isoformat(); avant = json.loads(pub.read_text())
    for r in avant:
        if r.get('s'): etat['offres'].setdefault(B.cle(r['u']), dict(source='main', r=r, depuis=auj))
    R = traiter(offres, etat, auj)
    for x in R: print({'deja': 'DÉJÀ EN LIGNE', 'doute': 'À TRANCHER', 'neuve': 'NOUVELLE'}[x['verdict']], '|', 'post' if x['post'] else 'en plus', '|', x['offre'], '|', x['lien'], *(['| sur la page :', x['en_ligne']] if x['en_ligne'] else []))
    if mode == 'controler':
        en_ligne = set()
        for i in range(40):
            with urllib.request.urlopen(f'https://www.dara-advisory.com/jobs/jobs.json?v={time.time()}', timeout=20) as f: en_ligne = {code(r['u']) for r in json.load(f) if not r.get('l') or r['l'] >= auj}
            manque = [x['offre'] for x in R if x['post'] and x['lien'].split('=')[-1] not in en_ligne]
            if not manque: print('TOUS LES LIENS DU POST SONT EN LIGNE'); return 0
            time.sleep(15)
        print('LIENS PAS ENCORE EN LIGNE :', ' ; '.join(manque)); return 1
    if any(x['verdict'] == 'doute' for x in R): print('\nÀ trancher : lire les deux annonces, puis remplir « decision ». Rien ne sera publié avant.'); return 2 if mode == 'publier' else 0
    liste, _ = B.selection(etat, json.loads((B.ICI / 'sources.json').read_text())); err = B.controler(liste, etat.get('total', 0))
    if len({code(r['u']) for r in liste}) != len(liste): err.append('deux offres ont le même code court')
    perdues = {r['u'] for r in avant} - {r['u'] for r in liste}
    if err: print('BLOQUÉ :', ' ; '.join(err)); return 1
    print(f"\n{len(avant)} offres avant, {len(liste)} après, dont {sum(x['verdict'] == 'neuve' for x in R)} nouvelles.", f'{len(perdues)} remplacée(s) : ' + ' ; '.join(perdues) if perdues else '')
    em = json.loads((B.RACINE / 'jobs' / 'employeurs.json').read_text()); nus = sorted({o['e'] for o in offres if not em.get(o['e'], {}).get('l') or not em.get(o['e'], {}).get('p')})
    if nus: print('Employeurs sans logo ou sans phrase :', ', '.join(nus))
    if mode == 'publier':
        etat['total'] = len(liste); pub.write_text(json.dumps(liste, ensure_ascii=False, indent=0)); fe.write_text(json.dumps(etat, ensure_ascii=False, indent=0)); print('Fichiers écrits.')
    return 0


if __name__ == '__main__': sys.exit(main(*sys.argv[1:3]))
