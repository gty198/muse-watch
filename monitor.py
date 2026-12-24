from datetime import date, datetime, timezone, timedelta
import json, re, html, time, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
CAT = json.loads((ROOT/'regions.json').read_text())
EU = set('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE'.split())
INITIAL = EU | set('US CA JP SG MX AU GB BR KR CH NO IS LI TW HK NZ SA AE QA KW BH OM'.split())
# Local launch days, distinct from the UTC date on a press release.
BATCHES = {
    '2026-09-08': {'US'}, '2026-09-18': {'CA'}, '2026-10-23': {'JP'},
    '2026-10-27': {'SG'}, '2026-11-05': {'MX'}, '2026-11-17': {'AU'},
    '2026-11-24': {'GB'}, '2026-12-03': {'BR'}, '2026-12-07': EU | {'CH'},
    '2026-12-10': set('KR NO IS LI TW HK NZ SA AE QA KW BH OM'.split()),
    '2026-12-16': {'IN'}, '2026-12-17': {'IL'},
}
DATES = {c:day for day,codes in BATCHES.items() for c in codes}

def attach_dates(rows, tracker, now):
    latest = datetime.fromtimestamp(now, timezone(timedelta(hours=14))).date()
    for code, item in rows.items():
        if code in DATES:
            item['opened'] = DATES[code]
        elif isinstance(tracker,dict) and item['level'] >= 2:
            try:
                day = date.fromisoformat(tracker.get(code) or '')
            except (ValueError,TypeError):
                continue
            if date(2026,9,8) <= day <= latest:
                item['opened'] = day.isoformat()

BASE = 'https://www.facebook.com/business/news/more-ways-to-grow-your-small-business-with-muse'
INDIA = 'https://about.fb.com/news/2026/12/muse-is-now-available-in-india-the-worlds-first-personal-ai-agent-built-for-everyone/'
ISRAEL = 'https://www.israelhayom.com/2026/12/17/meta-launches-its-ai-agent-in-isRAEL-including-on-whatsapp/'
URLS = {'news':'https://about.fb.com/feed/', 'meta':BASE,
        'tracker':'https://metaamuse.com/rollout-tracker/', 'guide':'https://getmusehelp.com/muse-not-in-your-country/'}
NAMES = {'news':'Meta 新闻室','meta':'Meta 地区公告','tracker':'MetaAmuse','guide':'GetMuseHelp'}
ALTERNATE = 'https://metamuseai.site/muse/availability/'
N = {v[1].casefold():k for k,v in CAT.items()}
N.update({'us':'US','uk':'GB','uae':'AE','korea':'KR','hong kong':'HK','macau':'MO','macao':'MO',
          'china mainland':'CN','mainland china':'CN','czech republic':'CZ','turkey':'TR','the uk':'GB','the us':'US'})
def names(raw):
    codes = set()
    for name in raw:
        name = name.strip().casefold()
        if name in ('eu','european union','the eu'):
            codes.update(EU)
        elif name in N:
            codes.add(N[name])
        else:
            raise ValueError('未识别地区 '+name[:40])
    return codes

def parse(key, raw):
    if key == 'news':
        items = ET.fromstring(raw).findall('./channel/item')
        if not items: raise ValueError('订阅内容为空')
        results = []
        for it in items:
            t = html.unescape(it.findtext('title','')).strip()
            url = it.findtext('link','')
            if not re.search(r'\bmuse\b',t,re.I) or not url.startswith('https://about.fb.com/'): continue
            m = re.search(r'\bMuse\s+(?:is\s+)?(?:now\s+)?(?:available in|launches in|arrives in|comes to|rolls out in|expands to|now in)\s+(?:the\s+)?([^:–—!?|]+)',t,re.I)
            codes = set()
            if m:
                try: codes = names(re.split(r', (?:and )?| and | & ',m[1].rstrip('.')))
                except ValueError:
                    place = re.split(r' and (?:connects|helps|brings|offers) ',m[1],flags=re.I)[0]
                    if place.casefold() in N: codes = names([place])
            results.append({'title':t[:200],'url':url,'codes':sorted(codes),'possible':bool(m or re.search(r'available in|more countries|new markets|more regions|rollout|rolls out|now in\b|expands to|coming to',t,re.I))})
        return results
    if key == 'meta':
        body = html.unescape(re.sub('<[^>]*>',' ',raw))
        match = re.search(r'Since launching in the US and Canada, Muse is now also available in ([^.]+)\.', ' '.join(body.split()),re.I)
        if not match: raise ValueError('未找到官方地区段落')
        codes = names(re.split(r', (?:and )?| and ',match[1])) | {'US','CA'}
    elif key == 'alternate':
        labels = re.findall(r'<tr><th scope="row">([^<]+)</th><td>[A-Za-z]+ [0-9]+, 20[0-9]{2}', raw)
        codes = names(part for label in labels for part in label.replace('European Union (27 countries)','EU').split(', '))
    elif key == 'guide':
        codes = names(re.findall(r'<p><strong>([^<]+)</strong>\s+—\s+\d+ \w+ 20\d\d',raw))
    else:
        obj = json.JSONDecoder().raw_decode(re.split(r'var D\s*=\s*',raw,maxsplit=1)[1])[0]
        codes = set(obj['live'])
    if not INITIAL.issubset(codes) or codes-set(CAT): raise ValueError('地区列表不完整或格式改变')
    if key == 'tracker':
        return {c:obj['live'][c].get('d') for c in sorted(codes)}
    return sorted(codes)

def fetch(key):
    p = subprocess.run(['/usr/bin/curl','-q','-fsSL','--compressed','--max-time','22','--connect-timeout','8',
                        '--proto','=https','--max-filesize','4800000',(ALTERNATE if key=="alternate" else URLS[key])],capture_output=True,timeout=27)
    if p.returncode: raise ValueError('网络请求失败 '+str(p.returncode))
    return parse(key,p.stdout.decode('utf8'))

def initial():
    rows = {c:{'level':3,'url':BASE} for c in INITIAL}
    rows.update(IN={'level':3,'url':INDIA},IL={'level':2,'url':ISRAEL})
    return dict(rows=rows,checks={},events=[],seen=[],at=0,news=[])
def change(s,c,level,url,alerts):
    old = s['rows'].get(c,{}).get('level',0)
    if old>=level: return
    s['rows'].setdefault(c,{}).update(level=level,url=url)
    msg = ('','单一来源，待核实','两份名单均已列入','Meta 已公告')[level]
    alerts.append((msg+' · '+CAT[c][0],url))
def collect(s,results,now):
    alerts=[]
    for k,v in results.items():
        check=s['checks'].setdefault(k,{'url':URLS[k],'name':NAMES[k],'ok':0,'errors':0})
        if isinstance(v,Exception):
            check.update(errors=check['errors']+1,error=str(v)[:90])
            if check['errors']==3: alerts.append((NAMES[k]+' 连续三次检查失败',URLS[k]))
            continue
        check.update(ok=now,errors=0,error='',count=len(v))
        if k=='news':
            s['news']=v
            for item in v:
                if item['codes']:
                    for c in item['codes']: change(s,c,3,item['url'],alerts)
                elif item['possible'] and item['url'] not in s['seen']:
                    alerts.append(('需核实公告 · '+item['title'],item['url']))
                if item['url'] not in s['seen']: s['seen'].append(item['url'])
            s['seen']=s['seen'][-500:]
        if k=='meta':
            for c in v: change(s,c,3,BASE,alerts)
    for k in ('tracker','guide'):
        if isinstance(results.get(k),(list,dict)):
            for c in results[k]:
                other=results.get('guide' if k=='tracker' else 'tracker')
                both=isinstance(other,(list,dict)) and c in other
                change(s,c,2 if both else 1,URLS[k],alerts)
    attach_dates(s['rows'],results.get('tracker'),now)
    s['at']=now
    s['events']=([dict(at=now,text=t,url=u) for t,u in alerts]+s['events'])[:200]
    return alerts
