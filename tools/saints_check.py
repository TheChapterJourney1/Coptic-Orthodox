#!/usr/bin/env python3
"""فحص بيانات القديسين قبل الرفع:  python3 tools/saints_check.py [--freeze]"""
import json,os,re,sys,datetime
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D=os.path.join(ROOT,'data','saints')
KINDS={'fact','tradition','scripture','quote','commentary','reflection'}
NEEDREF={'fact','tradition','quote','commentary'}
err=[];warn=[]
E_=err.append;W_=warn.append
def vdate(s):
    try:return datetime.date.fromisoformat(s).isoformat()==s
    except Exception:return False
def J(p):return json.load(open(p,encoding='utf8'))
cfg=J(os.path.join(D,'config.json'))
if cfg.get('timezone')!='Africa/Cairo':E_('timezone لازم Africa/Cairo')
RS={}
rp=os.path.join(D,'saints.json')
if os.path.exists(rp):RS={r['index']['id']:r for r in J(rp)['records']}
VER=J(os.path.join(D,'verification.json')).get('verified',{}) if os.path.exists(os.path.join(D,'verification.json')) else {}
ids={};pub=[]
for b in cfg.get('batches',[]):
    f=os.path.join(ROOT,b['file'])
    if not os.path.exists(f):E_('ملف الدفعة مش موجود: '+b['file']);continue
    for s in J(f).get('saints',[]):
        i=s.get('id','?')
        if not re.fullmatch(r'[a-z0-9_\-]+',i or ''):E_(f'{i}: معرّف غير صالح');continue
        if i in ids:E_(f'{i}: معرّف مكرر');continue
        ids[i]=1
        st=s.get('status')
        if st not in('draft','researching','reviewed','published'):E_(f'{i}: status غير معروف')
        if st!='published':continue
        if not vdate(s.get('revealDate')):E_(f'{i}: منشور بتاريخ غير صالح');continue
        pub.append(s)
        if not s.get('name') or not s.get('blurb'):E_(f'{i}: منشور من غير اسم أو نبذة')
        r=RS.get(i)
        if r:
            blocks=[b for sec in r['detail']['sections'] for b in sec['blocks']]
            ok=set(VER.get(i,[]))
            miss=[n for n in range(len(blocks)) if n not in ok]
            if miss:E_(f'{i}: فقرات منشورة من غير تحقق: {miss}')
        else:E_(f'{i}: مفيش سجل بحث')
        im=s.get('img')
        if im:
            if not os.path.exists(os.path.join(ROOT,im.get('src',''))):E_(f'{i}: ملف الصورة مش موجود')
            for k in('credit','license','sourceUrl'):
                if not im.get(k):E_(f'{i}: الصورة من غير {k}')
        if s.get('hasDetail'):
            df=os.path.join(D,'s',i+'.json')
            if not os.path.exists(df):E_(f'{i}: hasDetail=true من غير ملف تفصيلي');continue
            d=J(df)
            if d.get('id')!=i:E_(f'{i}: الملف التفصيلي لقديس تاني')
            if (d.get('review') or {}).get('status') not in('reviewed','published'):E_(f'{i}: التفصيلي غير مراجع')
            src={x.get('id') for x in d.get('sources',[])}
            for sec in d.get('sections',[]):
                for blk in sec.get('blocks',[]):
                    k=blk.get('kind')
                    if k not in KINDS:E_(f'{i}: نوع غير معروف {k}')
                    if k in NEEDREF and not blk.get('refs'):E_(f'{i}: فقرة {k} من غير مرجع')
                    for x in blk.get('refs',[]):
                        if x not in src:E_(f'{i}: مرجع غير موجود {x}')
dates={}
for s in pub:
    if s['revealDate'] in dates:E_(f'تاريخ مكرر {s["revealDate"]}')
    dates[s['revealDate']]=s['id']
lp=os.path.join(D,'dates.lock.json')
if os.path.exists(lp):
    cur={s['id']:s['revealDate'] for s in pub}
    for i,dt in J(lp).items():
        if i not in cur:E_(f'{i}: كان منشور واختفى')
        elif cur[i]!=dt:E_(f'{i}: التاريخ اتغيّر من {dt} إلى {cur[i]}')
if '--freeze' in sys.argv and not err:
    json.dump({s['id']:s['revealDate'] for s in pub},open(lp,'w',encoding='utf8'),ensure_ascii=False,indent=1);print('تم تثبيت',len(pub))
print('منشور:',len(pub),'| أخطاء:',len(err),'| تحذيرات:',len(warn))
for m in err:print('خطأ  :',m)
for m in warn:print('تحذير:',m)
sys.exit(1 if err else 0)
