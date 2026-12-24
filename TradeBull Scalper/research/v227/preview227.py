from replay import *
from PIL import Image,ImageDraw,ImageFont
dest=root.parent/'outputs'
def font(n,b=False,mono=False):
 return ImageFont.truetype('C:/Windows/Fonts/'+('consola' if mono else 'segoeui')+('b' if b else '')+'.ttf',n)
def render(r):
 s=r['symbol'];b=s.startswith('BTC');side=int(r['direction']);entry=float(r['entry']);stamp=int(r['entryMS'])
 m=np.load(data/(s+'M1.npy'));h=np.load(data/(s+'M15.npy'));z=indicators(m,h)
 ticks=np.load(data/(s+'-exact.npy'),mmap_mode='r');t=ticks[ticks['time_msc'].searchsorted(stamp)]
 assert t['time_msc']==stamp and entry==t['ask' if side==1 else 'bid']
 i=m['time'].searchsorted(stamp//60000*60)
 bars=m[i-58:i];hi=max(bars[-20:]['high']);lo=min(bars[-20:]['low'])
 _,rsi,atr,bias,slope=z[i]
 tp=entry+side*min(120 if b else 9,max(20 if b else 2,atr*2))
 sl=entry-side*min(80 if b else 6,max(15 if b else 1.5,atr*1.5))
 f=ema(m['close'],9)[i-1];l=ema(m['close'],21)[i-1]
 def score(v):
  return int(20+25*(bias*v>0 and v*slope>=atr*(.05 if b else .03))+15*((f-l)*v>0)+15*(v*(rsi-50)>=10)+25*((t['bid']>=hi+.1*atr) if v>0 else (t['bid']<=lo-.1*atr)))
 blue='#66b9ef';gold='#f4c063';red='#ff7c82';green='#39d6af';purple='#cb9bff';muted='#9aadc4';ink='#eef6ff'
 a=Image.new('RGB',(1280,720),'#091320');p=ImageDraw.Draw(a)
 def label(x,y,msg,n=18,col=ink,bold=False,mono=False,anchor='lm'):
  p.text((x,y),msg,font=font(n,bold,mono),fill=col,anchor=anchor)
 def dash(x0,x1,y,col,k=7):
  for x in range(x0,x1,k+5):p.line((x,y,min(x+k,x1),y),col,2)
 def fmt(v):return f'{v:,.2f}' if b else f'{v:,.3f}'
 label(32,32,'TRADEBULL   /   2.27',17,green,True)
 label(31,76,s+'   ·   M1',33,ink,True)
 label(360,79,utc(stamp/1000)[:19].replace('T','  ')+' UTC',18,muted,False,True)
 label(1240,49,'OFFLINE REPLAY    /    ENTRY SNAPSHOT',17,gold,True,False,'rm')
 p.rounded_rectangle((26,115,1253,585),12,'#101f31')
 levels=[(hi,'Resistance',blue),(lo,'Support',blue),(hi+atr*.1,'Upper break',gold),(lo-atr*.1,'Lower break',gold),(sl,'Stop loss',red),(tp,'Take profit',purple),(entry,'Buy' if side>0 else 'Sell',green if side>0 else red)]
 low=min(min(bars['low']),min(v[0] for v in levels));high=max(max(bars['high']),max(v[0] for v in levels))
 def y(v):return int(548-396*(v-low)/(high-low))
 p.rectangle((609,132,914,566),'#142940')
 for j in range(6):p.line((42,151+79*j,950,151+79*j),'#20374b')
 for j,bar in enumerate(bars):
  x=47+j*15;col=green if bar['close']>=bar['open'] else red
  p.line((x,y(bar['high']),x,y(bar['low'])),col,1)
  a1,a2=sorted([y(bar['open']),y(bar['close'])]);p.rectangle((x-4,a1,x+4,max(a1+1,a2)),col)
 prev=108;items=[]
 for val,name,col in sorted(levels,reverse=True):
  yy=y(val);ty=max(yy,prev+32);items.append([val,name,col,yy,ty]);prev=ty
 top=598
 for item in reversed(items):item[4]=min(item[4],top-32);top=item[4]
 for val,name,col,yy,ty in items:
  if col==blue:p.line((610,yy,950,yy),blue,2)
  else:dash(610 if col==gold else 43,950,yy,col,3 if col==gold else 10)
  p.line((950,yy,976,ty,988,ty),col,1)
  label(997,ty,name,17,col,True);label(1235,ty,fmt(val),19,col,True,True,'rm')
 p.ellipse((914,y(entry)-6,926,y(entry)+6),fill=ink)
 for j,(key,value) in enumerate([('M15 TREND','Up' if bias>0 else 'Down'),('SETUP / 100',f'Buy {score(1)}    Sell {score(-1)}'),('OPEN AT ENTRY','1   ×   0.01 lot'),('FLOATING',f'-${(t["ask"]-t["bid"])*(.01 if b else 1):.2f}'),('EXTRA RISK','Locked   /   unverified')]):
  x=[34,228,533,768,961][j];label(x,614,key,14,muted,True);label(x,643,value,20,gold if j==4 else ink,True)
 label(34,692,'Shaded area = last 20 closed candles.   Setup points are not win probabilities.   Historical illustration, not an MT5 screenshot.',16,muted)
 a.save(dest/(s+'-227.png'));return a
rows=list(csv.DictReader((out/'guarded227.csv').open()))
imgs=[render(next(r for r in rows if r['entryMS']==str(ts))) for ts in [1797067800310,1797268020020]]
a=Image.new('RGB',(1280,1440))
for j,x in enumerate(imgs):a.paste(x,(0,720*j))
a.resize((800,900),Image.Resampling.LANCZOS).save(dest/'TradeBull-charts.png')

