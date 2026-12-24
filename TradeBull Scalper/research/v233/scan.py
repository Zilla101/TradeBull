from pathlib import Path
import hashlib,re,json,zipfile,collections
r=Path(__file__).resolve().parent
with zipfile.ZipFile(r.parent/'vault.zip') as z:
 assert z.testzip() is None
 entries=[p for p in z.namelist() if '/strategies/' in p and not p.endswith('/')]
 types=collections.Counter(Path(x).suffix for x in entries)
 patterns=['Donchian','Keltner','VWAP','Scalp','ATR','Pine','Bollinger','ADX','breakout','pullback','gold','XAUUSD','BTC','martingale','grid','retest']
 counts=collections.Counter();sha=set();snippets=set();names=[]
 for p in entries:
  raw=z.read(p);sha.add(hashlib.sha256(raw).hexdigest());text=raw.decode('utf8','replace')
  code=re.findall(r'```[^\n]*\n(.*?)```',text,re.S)
  if code:snippets.add(hashlib.sha256(re.sub(r'\s+','',''.join(code)).encode()).hexdigest())
  for k in patterns:
   if k.lower() in text.lower():counts[k]+=1
  names.append(Path(p).name)
 print(len(entries),types,len(sha),len(snippets),counts)
 for k in ['donchian','Keltner','VWAP']:
  print([x for x in names if k.lower() in x.lower() and any(t in x.lower() for t in ['atr','scalp','breakout','pullback'])][:6])
 (r/'inventory.json').write_text(json.dumps(dict(commit=(r.parent/'vault.sha').read_text().strip(),files=len(entries),extensions=types,uniqueFiles=len(sha),distinctFencedBlocksByFile=len(snippets),mentions=counts),indent=2))
 (r/'names.txt').write_text('\n'.join(names),encoding='utf8')
