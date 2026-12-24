"""Export public region data and a static dashboard. No local state or credentials."""
import argparse
import shutil
import json
import time
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import monitor as m

def previous():
    # Never reset accumulated evidence if the published snapshot is temporarily unavailable.
    url = 'https://gty198.github.io/muse-watch/status.json?t=' + str(int(time.time()))
    raw = subprocess.check_output(['/usr/bin/curl','-q','-fsS','--compressed','--retry','3',
        '--max-time','20','--max-filesize','1000000',url],timeout=100)
    doc = json.loads(raw)
    if not m.INITIAL.issubset(doc['rows']) or not set(doc['rows']).issubset(m.CAT):
        raise ValueError('Unexpected snapshot')
    return {k:doc[k] for k in ('rows','seen','checks','events','at')}

def build(seed=False):
    state = m.initial() if seed else previous()
    results = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {k:pool.submit(m.fetch,k) for k in m.URLS}
        for k,future in jobs.items():
            try:
                results[k]=future.result()
                print(k,len(results[k]))
            except Exception as exc:
                print('::warning::',k,type(exc).__name__,str(exc)[:100])
                results[k]=ValueError('来源暂时无法读取')
    if isinstance(results['guide'], Exception):
        try:
            results['guide'] = m.fetch('alternate')
            m.URLS['guide'] = m.ALTERNATE
            m.NAMES['guide'] = 'MetaMuseAI · 备用'
            print('Alternate list:',len(results['guide']))
        except Exception as exc:
            print('::warning:: Alternate list unavailable',str(exc)[:100])
    if all(isinstance(v,Exception) for v in results.values()):
        raise RuntimeError('All sources unavailable. Keeping the previous site.')
    for key,check in state['checks'].items():
        check.update(name=m.NAMES[key],url=m.URLS[key])
    m.collect(state,results,int(time.time()))
    state.pop('news',None)
    out=Path('_site')
    out.mkdir(exist_ok=True)
    shutil.copyfile('index.html',out/'index.html')
    (out/'status.json').write_text(json.dumps(dict(state,catalog=m.CAT),ensure_ascii=False,separators=(',',':')))
    print('Published records:',len(state['rows']),'events:',len(state['events']))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--seed',action='store_true')
    build(ap.parse_args().seed)
