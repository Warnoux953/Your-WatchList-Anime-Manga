import re, urllib.request, urllib.parse, sys
UA={'User-Agent':'watchlist-builder/1.0 (personal project)'}
for t in ['one punch man','gachiakuta','mushoku tensei','jujutsu kaisen','your name','kaguya-sama']:
    q='bib.title all "%s" and bib.doctype any "a"' % t
    u='https://catalogue.bnf.fr/api/SRU?version=1.2&operation=searchRetrieve&recordSchema=dublincore&maximumRecords=50&query='+urllib.parse.quote(q)
    s=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read().decode()
    print('==',t,re.search(r'numberOfRecords>(\d+)',s).group(1))
    for rec in re.findall(r'<oai_dc:dc.*?</oai_dc:dc>',s,re.S)[:50]:
        ti=re.findall(r'<dc:title>(.*?)</dc:title>',rec); pu=re.findall(r'<dc:publisher>(.*?)</dc:publisher>',rec); da=re.findall(r'<dc:date>(.*?)</dc:date>',rec)
        print('  ',(ti[0] if ti else '')[:110],'|',(pu[0] if pu else '')[:25],'|',da[:1])
