from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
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

def attach_dates(rows):
    for code, item in rows.items():
        if code in DATES:
            item['opened'] = DATES[code]

def effective_day(item):
    # Publication day is an opening day only when the announcement explicitly says so.
    summary = html.unescape(re.sub('<[^>]*>', ' ', item.findtext('description','')))
    if not re.search(r'\b(?:from today|starting today|available today|launches today)\b', summary, re.I):
        return None
    try:
        return parsedate_to_datetime(item.findtext('pubDate','')).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return None

BASE = 'https://www.facebook.com/business/news/more-ways-to-grow-your-small-business-with-muse'
INDIA = 'https://about.fb.com/news/2026/12/muse-is-now-available-in-india-the-worlds-first-personal-ai-agent-built-for-everyone/'
ISRAEL = 'https://www.israelhayom.com/2026/12/17/meta-launches-its-ai-agent-in-isRAEL-including-on-whatsapp/'
URLS = {'news':'https://about.fb.com/feed/', 'meta':BASE}
NAMES = {'news':'Meta 新闻室','meta':'Meta 地区公告'}
REFERENCES = ('allabout', 'metamuse')
URLS.update(allabout='https://allaboutmuse.com/availability/',
            metamuse='https://metamuseai.site/muse/availability/')
NAMES.update(allabout='All About Muse', metamuse='MetaMuseAI')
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

def parse_reference(key, raw):
    # Only dated live listings, not the FAQ, waitlist or country lookup.
    if key == 'allabout':
        pairs = re.findall(r'<h3>\s*([^<]+?)\s*<span class="av-date">\s*since\s*<time datetime="(\d{4}-\d{2}-\d{2})"', raw, re.I)
    else:
        pairs = re.findall(r'<tr>\s*<th scope="row">([^<]+)</th>\s*<td>\s*([A-Za-z]+ \d{1,2}, 20\d{2})', raw, re.I)
    latest = datetime.now(timezone(timedelta(hours=14))).date()
    dates = {}
    for label, stamp in pairs:
        day = date.fromisoformat(stamp) if key == 'allabout' else datetime.strptime(stamp, '%B %d, %Y').date()
        if not date(2026,9,8) <= day <= latest:
            continue
        countries = html.unescape(label).replace('European Union (27 countries)', 'European Union')
        parts = [countries] if countries.strip().casefold() in N else re.split(r',\s*(?:and )?| and | & ', countries)
        for code in names(parts):
            dates[code] = day.isoformat()
    if not INITIAL.issubset(dates):
        raise ValueError('未获取到完整的已开放地区名单')
    return dates

def published_at(item):
    try:
        dt = parsedate_to_datetime(item.findtext('pubDate',''))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except (TypeError, ValueError, OverflowError):
        return None

def latest_news(previous, incoming):
    unique = {}
    for item in [*previous,*incoming]:
        url = item.get('url','')
        if not url.startswith('https://about.fb.com/') or not item.get('title'):
            continue
        if url not in unique or (item.get('published') or 0) >= (unique[url].get('published') or 0):
            unique[url] = item
    return sorted(unique.values(),key=lambda item:item.get('published') or 0,reverse=True)[:10]

def parse(key, raw):
    if key in REFERENCES:
        return parse_reference(key, raw)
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
            results.append({'published':published_at(it),'opened':effective_day(it),'title':t[:200],'url':url,'codes':sorted(codes),'possible':bool(m or re.search(r'available in|more countries|new markets|more regions|rollout|rolls out|now in\b|expands to|coming to',t,re.I))})
        return results
    if key == 'meta':
        body = html.unescape(re.sub('<[^>]*>',' ',raw))
        match = re.search(r'Since launching in the US and Canada, Muse is now also available in ([^.]+)\.', ' '.join(body.split()),re.I)
        if not match: raise ValueError('未找到官方地区段落')
        codes = names(re.split(r', (?:and )?| and ',match[1])) | {'US','CA'}
        if not INITIAL.issubset(codes) or codes-set(CAT):
            raise ValueError('地区列表不完整或格式改变')
        return sorted(codes)
    raise ValueError('未知来源')

def fetch(key):
    retry = ['--retry','1','--retry-delay','2','--retry-connrefused'] if key in REFERENCES else []
    p = subprocess.run(['/usr/bin/curl','-q','-fsSL','--compressed',*retry,'--max-time','22','--connect-timeout','8',
                        '--proto','=https','--max-filesize','4800000',URLS[key]],capture_output=True,timeout=52)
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
    label = {1:'单一来源，待核实',2:'多方报道',3:'Meta 已公告'}[level]
    alerts.append((label+' · '+CAT[c][0],url))
def collect(s,results,now):
    alerts=[]
    s['checks'] = {k:v for k,v in s['checks'].items() if k in URLS}
    s['events'] = [e for e in s['events'] if not (
        e['text'].endswith('连续三次检查失败') and e['url'] not in URLS.values())]
    for k,v in results.items():
        if k not in URLS: continue
        check=s['checks'].setdefault(k,{'url':URLS[k],'name':NAMES[k],'ok':0,'errors':0})
        if isinstance(v,Exception):
            check.update(errors=check['errors']+1,error=str(v)[:90])
            if check['errors']==3: alerts.append((NAMES[k]+' 连续三次检查失败',URLS[k]))
            continue
        check.update(ok=now,errors=0,error='',count=len(v))
        if k=='news':
            s['news']=latest_news(s.get('news',[]),v)
            for item in v:
                if item['codes']:
                    for c in item['codes']:
                        change(s,c,3,item['url'],alerts)
                        if item.get('opened'):
                            s['rows'][c].setdefault('opened',item['opened'])
                elif item['possible'] and item['url'] not in s['seen']:
                    alerts.append(('需核实公告 · '+item['title'],item['url']))
                if item['url'] not in s['seen']: s['seen'].append(item['url'])
            s['seen']=s['seen'][-500:]
        if k=='meta':
            for c in v: change(s,c,3,BASE,alerts)
    # Require both sites to agree during this run before promoting a new listing.
    sources = {k:results[k] for k in REFERENCES if isinstance(results.get(k),dict)}
    for code in sorted(set().union(*(d.keys() for d in sources.values()))):
        found = [k for k,items in sources.items() if code in items]
        change(s,code,len(found),URLS[found[0]],alerts)
        entry = s['rows'][code]
        days = {sources[k][code] for k in found}
        if len(found)==2 and len(days)==1:
            entry.setdefault('opened',days.pop())
    attach_dates(s['rows'])
    s['at']=now
    s['events']=([dict(at=now,text=t,url=u) for t,u in alerts]+s['events'])[:200]
    return alerts
