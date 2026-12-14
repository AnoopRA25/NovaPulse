import re, shutil, json
from pathlib import Path
dest=Path(__file__).parent
try:
    src=Path(input('Paste your old NovaPulse5 or Overdrive folder path, then press Enter: ').strip().strip('"'))
    if (dest/'games.json').exists():raise ValueError('Ultimate already has a library. No files changed.')
    data=json.loads((src/'games.json').read_text(encoding='utf8'))
    titles={k:str(v)[:80] for k,v in data['games'].items() if re.fullmatch('[a-f0-9]{1,32}',k)}
    history=[]
    for h in data['history']:
        uid=h['id']
        if not re.fullmatch('[a-f0-9]{32}',uid):continue
        values=[None if n is None else float(n) for n in h['avg']]
        if len(values)!=4:continue
        history.append(dict(id=uid,name=str(h['name']),start=float(h['start']),duration=int(h['duration']),avg=values,n=int(h['n']),profile=str(h['profile'])))
    print(len(titles),'titles and',len(history),'sessions found.')
    if input('Copy library and available CSV files? [y/N] ').lower()=='y':
        for h in history:
            filename=h['id']+'.csv'
            if (src/filename).is_file() and not (dest/filename).exists():shutil.copyfile(src/filename,dest/filename)
        with (dest/'games.json').open('x') as f:json.dump(dict(games=titles,history=history),f,allow_nan=False)
        print('Import complete. Your V5 folder is unchanged.')
except Exception as e:print('Import failed:',e)
