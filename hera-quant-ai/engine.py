import csv, json, sys
from datetime import datetime,time
from zoneinfo import ZoneInfo
from pathlib import Path
ET=ZoneInfo('America/New_York')
def load(path):
    rows=[]
    with open(path) as f:
        for r in csv.DictReader(f):
            t=datetime.fromisoformat(r['timestamp'])
            if t.tzinfo is None: raise ValueError('Timestamp must include timezone')
            o,h,l,c=[float(r[k]) for k in ('open','high','low','close')]
            if not l<=min(o,c)<=max(o,c)<=h: raise ValueError('Invalid OHLC')
            rows.append((t.astimezone(ET),o,h,l,c))
    if any(a[0]>=b[0] for a,b in zip(rows,rows[1:])): raise ValueError('Unsorted or duplicate timestamps')
    return rows

def run(rows,cfg):
    from collections import defaultdict
    days=defaultdict(list)
    for r in rows: days[r[0].date()].append(r)
    results=[]
    for day,bars in sorted(days.items()):
        for name,start,end,entry,finish in [('NY',time(8,12),time(9,12),time(9,30),time(10)),('London',time(1,12),time(2,12),time(3),time(4))]:
            rng=[r for r in bars if start<=r[0].time()<end]
            if len(rng)!=60 or any((b[0]-a[0]).total_seconds()!=60 for a,b in zip(rng,rng[1:])): continue
            hi=max(r[2] for r in rng); lo=min(r[3] for r in rng)
            window=[r for r in bars if entry<=r[0].time()<finish]
            expected=30 if name=='NY' else 60
            if len(window)!=expected or any((b[0]-a[0]).total_seconds()!=60 for a,b in zip(window,window[1:])): continue
            for i,r in enumerate(window[:-1]):
                short=r[2]>hi and lo<r[4]<hi; long=r[3]<lo and lo<r[4]<hi
                if short==long: continue
                side=1 if long else -1
                slip=cfg['slippage_ticks']*cfg['tick_size']; price=window[i+1][1]+side*slip
                stop=(r[3]-cfg['tick_size']) if long else (r[2]+cfg['tick_size']); target=(hi+lo)/2
                risk=side*(price-stop)
                if risk<=0 or side*(target-price)<=0 or (risk+slip)*cfg['point_value']+cfg['round_trip_fee']>cfg['max_trade_risk']: continue
                exitprice=window[-1][4]-side*slip; reason='time'
                for b in window[i+1:]:
                    hitstop=b[3]<=stop if long else b[2]>=stop
                    hittarget=b[2]>=target if long else b[3]<=target
                    if hitstop:
                        exitprice=(min(stop,b[1]) if long else max(stop,b[1]))-side*slip; reason='stop'; break
                    if hittarget: exitprice=target-side*slip; reason='target'; break
                results.append(dict(date=str(day),session=name,side=side,entry=price,exit=exitprice,reason=reason,pnl=round(side*(exitprice-price)*cfg['point_value']-cfg['round_trip_fee'],2)))
                break
    return results

def main():
    cfg=json.loads(Path('config/settings.json').read_text()); rows=load(sys.argv[1]); dates=sorted({r[0].date() for r in rows}); cut=int(len(dates)*.7)
    if cut==0 or cut==len(dates): raise ValueError('Need multiple trading dates')
    split=dates[cut]; trades=run([r for r in rows if r[0].date()<split],cfg)
    out={'mode':'development_only','holdout_start':str(split),'trades':trades,'net_pnl':sum(t['pnl'] for t in trades),'status':'UNVERIFIED'}
    Path('reports/development.json').write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
if __name__=='__main__': main()
