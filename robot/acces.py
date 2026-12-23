import re, lecteurs as L, robot as B, urllib.parse
for u in '''https://careers.unops.org/ https://www.nrc.no/careers https://www.savethechildren.net/careers https://www.canalplusgroup.com/ https://montagegold.com/ https://www.afreximbank.com/careers/ https://www.accessbankplc.com/ https://www.colas.com/ https://www.holcim.com/careers https://www.pilship.com/careers/join-pil/ https://careers.vlisco.com/ https://huskpowersystems.com/Careers'''.split():
    try:
        t = L.lire(u, essais=1); l = [urllib.parse.urljoin(u, a) for a in re.findall(r'href=["\']([^"\'#]+)', t)]
        k = [x for x in dict.fromkeys(l) if re.search(r'career|job|vacanc|recrut|emploi|oraclecloud|workday|successfactors|teamtailor|webcruiter|avature|taleo|icims', x, re.I) and not re.search(r'wp-json|\.css|\.js|oembed', x)]
        print('OK', u, len(t), k[:14], flush=True)
        for x in [x for x in k if re.search(r'open|current|vacanc|opportunit|search|list|jobs?/?$', x, re.I)][:2]:
            try: t2 = L.lire(x, essais=1); print('OK   >', x, len(t2), [y for y in dict.fromkeys(re.findall(r'href=["\']([^"\'#]+)', t2)) if re.search(r'job|vacanc|requisition|position|oraclecloud|workday|successf|taleo|icims|webcruiter', y, re.I) and not re.search(r'wp-json|\.css|\.js', y)][:14], flush=True)
            except Exception as e: print('--   >', x, str(e)[:60])
    except Exception as e: print('--', u, str(e)[:80], flush=True)
