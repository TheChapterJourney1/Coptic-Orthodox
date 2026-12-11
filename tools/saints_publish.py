#!/usr/bin/env python3
"""نشر قديسين بتواريخ متتالية بعد التحقق:
python3 tools/saints_publish.py ID1 ID2 --from 2026-12-11
بيرفض أي قديس فيه فقرات من غير تحقق (verification.json)، وبيجيب النبذة والنقاط من سجل البحث،
وبيبني ملف التفاصيل s/<id>.json لو فيه 4 فقرات موثقة على الأقل (غير كده hasDetail=false)."""
import json,os,sys,datetime
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D=os.path.join(ROOT,'data','saints');MINB=4
J=lambda p:json.load(open(p,encoding='utf8'))
def W(p,o):
    os.makedirs(os.path.dirname(p),exist_ok=True);json.dump(o,open(p,'w',encoding='utf8'),ensure_ascii=False,indent=1)
args=[a for a in sys.argv[1:] if not a.startswith('--')]
start=None
if '--from' in sys.argv:start=sys.argv[sys.argv.index('--from')+1];args=[a for a in args if a!=start]
cfg=J(os.path.join(D,'config.json'))
RS={r['index']['id']:r for r in J(os.path.join(D,'saints.json'))['records']}
V=J(os.path.join(D,'verification.json'));VER=V['verified'];COR=V.get('corrections',{})
files=[(b['file'],J(os.path.join(ROOT,b['file']))) for b in cfg['batches']]
last=max([s['revealDate'] for f,d in files for s in d['saints'] if s.get('status')=='published'],default=None)
nxt=datetime.date.fromisoformat(start) if start else (datetime.date.fromisoformat(last)+datetime.timedelta(days=1) if last else None)
if nxt is None:sys.exit('حدد --from YYYY-MM-DD')
if last and nxt<=datetime.date.fromisoformat(last):sys.exit('التاريخ لازم يكون بعد آخر منشور '+last)
done=[]
for i in args:
    r=RS.get(i)
    if not r:sys.exit(i+': مفيش سجل بحث')
    blocks=[b for sec in r['detail']['sections'] for b in sec['blocks']]
    miss=[n for n in range(len(blocks)) if n not in set(VER.get(i,[]))]
    if miss:sys.exit(f'{i}: فقرات من غير تحقق {miss}. اتحقق منها وسجّلها في verification.json الأول')
    hit=False
    for f,d in files:
        for s in d['saints']:
            if s['id']!=i:continue
            hit=True
            if s.get('status')=='published':sys.exit(i+' منشور بالفعل')
            x=r['index'];s.update(status='published',revealDate=nxt.isoformat(),blurb=x['blurb'],aka=x.get('aka',[]),highlights=x.get('highlights',[]))
            if len(blocks)>=MINB:
                dt=r['detail'];cor=COR.get(i,{});cb=cor.get('blocks',{});cnt=[0]
                def blk(b):
                    k=cnt[0];cnt[0]+=1;o={kk:v for kk,v in b.items() if kk!='evidence'}
                    if str(k) in cb:o['text']=cb[str(k)]
                    return o
                W(os.path.join(D,'s',i+'.json'),{"id":i,"title":dt.get('title',''),"feast":({k:v for k,v in dt['feast'].items() if k!='evidence'} if dt.get('feast') else None),"intro":cor.get('intro',dt.get('intro','')),
                  "sections":[{"title":sec['title'],"blocks":[blk(b) for b in sec['blocks']]} for sec in dt['sections']],
                  "sources":dt['sources'],"review":{"status":"reviewed","date":datetime.date.today().isoformat()}});s['hasDetail']=True
            else:s['hasDetail']=False
            done.append((i,s['revealDate'],s['hasDetail']));nxt+=datetime.timedelta(days=1)
    if not hit:sys.exit(i+': مش في أي دفعة')
for f,d in files:W(os.path.join(ROOT,f),d)
for i,dt,h in done:print(i,'->',dt,'| صفحة تفصيلية' if h else '| نبذة فقط')
print('بعدها:  python3 tools/saints_check.py --freeze')
