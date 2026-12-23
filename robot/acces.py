"""Teste, depuis GitHub, l'accès aux sites que l'atelier ne peut pas joindre."""
import concurrent.futures as cf, re, sys
import lecteurs as L, robot as B
W = '''coke.wd1/coca-cola-careers visa.wd5/Visa absa.wd3/ABSAcareersite unilever.wd3/Unilever_Experienced_Professionals bayer.wd103/Bayer_External_Career_Site gevernova.wd5/Vernova_ExternalSite
gatesfoundation.wd1/Gates fhi.wd1/FHI_360_External_Career_Portal path.wd1/External worldvision.wd1/WorldVisionInternational pernodricard.wd3/pernod-ricard diageo.wd3/Diageo_Careers oldmutual.wd3/Old_Mutual_Careers
theglobalfund.wd1/External bpinternational.wd3/bpCareers firstquantum.wd3/External roche.wd3/roche-ext abbott.wd5/abbottcareers mastercard.wd1/CorporateCareers msh.wd503/External eiffage.wd3/Eiffage_Career
trafigura.wd3/Puma_Energy_Careers pg.wd5/1000 cnx.wd1/external_global saur.wd103/SAUR-Career mmc.wd1/MMC citi.wd5/2 msfoca.wd103/MSF_OCA'''.split()
P = '''https://www.afdb.org/en/about-us/careers/current-vacancies https://www.afdb.org/en/vacancies https://careers.unops.org/ https://jobs.unops.org/ https://careers.se.com/global/en/search-results https://jobs.undp.org/ https://estm.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs
https://www.nrc.no/careers https://drc.ngo/careers/ https://baobab.com/en/careers/ https://www.savethechildren.net/careers https://www.bii.co.uk/en/careers/ https://www.canalplusgroup.com/ https://jobs.canalplus.com/ https://montagegold.com/ https://www.afreximbank.com/careers/ https://www.attijariwafabank.com/ https://www.orabank.net/ https://www.accessbankplc.com/ https://www.colas.com/ https://www.holcim.com/careers
https://www.prosuma.ci/ https://www.somdia.com/ https://www.compagniefruitiere.com/ https://www.groupeduval.com/ https://www.sib.ci/ https://www.versusbank.com/ https://www.afriland.com/ https://institute.global/careers https://www.socium.sn https://apply.workable.com/api/v1/widget/accounts/nalamoney https://apply.workable.com/api/v1/widget/accounts/international-water-management-institute https://www.decathlon.careers https://api.reliefweb.int/v2/jobs?appname=dara-advisory&limit=1'''.split()
def w(x):
    h, site = x.split('/')
    try:
        r = L.workday({'hote': h + '.myworkdayjobs.com', 'site': site}); a = [o for o in r if B.pays(o['lieu'])]
        return f"OK {x} {len(r)} lues, {len(a)} zone : " + ' / '.join(o['titre'][:40] + ' (' + o['lieu'][:30] + ')' for o in a[:3])
    except Exception as e: return f'-- {x} {type(e).__name__} {str(e)[:80]}'
def p(u):
    try: t = L.lire(u, essais=1); return f'OK {u} {len(t)}'
    except Exception as e: return f'-- {u} {type(e).__name__} {str(e)[:80]}'
with cf.ThreadPoolExecutor(4) as e:
    for l in list(e.map(w, W)) + list(e.map(p, P)): print(l, flush=True)
