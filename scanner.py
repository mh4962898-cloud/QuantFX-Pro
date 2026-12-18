"""Local, read-only Angel One and Dhan futures scanner. Python 3.10+."""
import csv
import ipaddress
import io
import json
import math
import re
import socket
import threading
import time
import uuid
import webbrowser
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from statistics import mean
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

IST = timezone(timedelta(hours=5, minutes=30))
STEP = timedelta(minutes=5)
SITE = '127.0.0.1:8765'
MASTER = 'https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json'
SECTORS = 'https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv'
API = 'https://apiconnect.angelone.in/rest/'
DHAN_MASTER = 'https://images.dhan.co/api-data/api-scrip-master-detailed.csv'
STATE = dict(status='Choose Angel One or Dhan to connect', rows=[])
ACTIVE = None
LOCK = threading.Lock()


def publish(api, **fields):
    global STATE
    with LOCK:
        if getattr(api, 'stopped', None) is not None and api.stopped.is_set():
            raise InterruptedError()
        STATE = dict(fields,revision=uuid.uuid4().hex)


def dhan_contracts(records, today):
    result = {}
    for row in records:
        if row['EXCH_ID']!='NSE' or row['SEGMENT']!='D' or row['INSTRUMENT']!='FUTSTK':
            continue
        name = row['UNDERLYING_SYMBOL'].strip()
        expiry = datetime.fromisoformat(row['SM_EXPIRY_DATE'][:10]).date()
        if name and expiry>=today and (name not in result or expiry<result[name][0]):
            result[name] = (expiry, row['SECURITY_ID'], float(row['TICK_SIZE']))
    return result



def now():
    return datetime.now(IST)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def instruments(records, today):
    contracts = {}
    for x in records:
        if x['exch_seg'] != 'NFO' or x['instrumenttype'] != 'FUTSTK':
            continue
        expiry = datetime.strptime(x['expiry'], '%d%b%Y').date()
        name = x['name']
        if expiry >= today and (name not in contracts or expiry < contracts[name][0]):
            contracts[name] = (expiry, str(x['token']), float(x['tick_size']) / 100)
    return contracts


class FeedError(ValueError):
    """Only fixed labels and validated broker codes may reach the dashboard."""


def diagnostic(exc):
    if isinstance(exc, FeedError):
        return str(exc)
    if isinstance(exc, HTTPError):
        return 'HTTP '+str(exc.code)
    if isinstance(exc, TimeoutError):
        return 'timeout'
    if isinstance(exc, OSError):
        return 'network error'
    if isinstance(exc, json.JSONDecodeError):
        return 'invalid JSON'
    return 'missing or invalid data'


def blocked(exc):
    return isinstance(exc,DhanAccessError) or diagnostic(exc) in {'HTTP 401','HTTP 403','HTTP 429','AG8001','AG8002','AG8003'}


class Broker:
    name = 'Angel One'

    def contracts(self, today):
        with build_opener().open(MASTER, timeout=25) as f:
            return instruments(json.load(f), today)

    def __init__(self, credentials):
        self.stopped = threading.Event()
        self.client = build_opener(NoRedirect)
        self.last = 0
        with socket.create_connection(('apiconnect.angelone.in', 443), timeout=10) as s:
            local = s.getsockname()[0]
        public = str(ipaddress.IPv4Address(credentials['ip']))
        self.headers = {
            'X-ClientLocalIP': local, 'X-ClientPublicIP': public,
            'X-MACAddress': ':'.join(f'{b:02x}' for b in uuid.getnode().to_bytes(6,'big')),
            'X-UserType': 'USER', 'X-SourceID': 'WEB', 'Accept': 'application/json',
            'Content-Type': 'application/json', 'X-PrivateKey': credentials['key']}
        login = self.post('auth/angelbroking/user/v1/loginByPassword', {
            'clientcode': credentials['client'],
            'password': credentials['pin'], 'totp': credentials['totp']})
        self.headers['Authorization'] = 'Bearer ' + login['jwtToken'].removeprefix('Bearer ')

    def post(self, route, body):
        if self.stopped.wait(max(0, self.last + .55 - time.monotonic())):
            raise InterruptedError()
        self.last = time.monotonic()
        req = Request(API + route, json.dumps(body).encode(), self.headers)
        with self.client.open(req, timeout=8) as response:
            obj = json.load(response)
        if obj.get('status') is not True:
            code = str(obj.get('errorcode',''))
            raise FeedError(code if re.fullmatch(r'A[A-Z][0-9]{4}',code) else 'SmartAPI rejected request')
        return obj['data']

    def history(self, token, end, oi=False, index=False, review=False, interval="FIVE_MINUTE"):
        start = end.replace(hour=9, minute=15)
        if review and index:
            start -= timedelta(days=14)
        elif not review and not oi and not index:
            start -= timedelta(days=7)
        return self.post('secure/angelbroking/historical/v1/' +
                         ('getOIData' if oi else 'getCandleData'), {
            'exchange': 'NSE' if index else 'NFO', 'symboltoken': token,
            'interval': interval, 'fromdate': start.strftime('%Y-%m-%d %H:%M'),
            'todate': (end-timedelta(minutes=1)).strftime('%Y-%m-%d %H:%M')})


class DhanAccessError(FeedError):
    """Stop the session until the operator reconnects."""


def dhan_denial(response, plan):
    # Never forward response messages, which can include account details.
    try:
        body = json.loads(response.read(16384))
    except (ValueError, OSError):
        body = {}
    if not isinstance(body, dict):
        body = {}
    errors = body.get('data')
    code = str(body.get('errorCode') or body.get('error_code') or '')
    if not code and isinstance(errors,dict):
        code = next((k for k in errors if re.fullmatch(r'80[6-9]|810',k)), '')
    prefix = 'Dhan HTTP '+str(response.code)+' · '
    if code in ('806','DH-902'):
        return prefix+code+' · Check Data APIs access in Dhan Web, then reconnect'
    if code in ('807','808','809','810','DH-901'):
        return prefix+code+' · Verify Client ID and reconnect with a fresh Dhan token'
    return prefix+'Data plan at login · '+plan+' · Check Data APIs and reconnect with a fresh token'


class Dhan:
    name = 'Dhan'

    def __init__(self, credentials):
        self.client = build_opener(NoRedirect)
        self.stopped = threading.Event()
        self.last = 0
        self.oi = {}
        self.headers = {'access-token':credentials['token'], 'client-id':credentials['client'],
                        'dhanClientId':credentials['client'], 'Content-Type':'application/json',
                        'Accept':'application/json'}
        profile = self.request('profile')
        if str(profile.get('dhanClientId',''))!=credentials['client']:
            raise ValueError('Wrong account')
        self.plan = {'active':'Active','deactive':'Inactive','inactive':'Inactive'}.get(
            str(profile.get('dataPlan','')).strip().lower(),'Unknown')

    def request(self, route, payload=None):
        if self.stopped.wait(max(0,self.last+.25-time.monotonic())):
            raise InterruptedError()
        self.last = time.monotonic()
        req = Request('https://api.dhan.co/v2/'+route,
                      None if payload is None else json.dumps(payload).encode(),self.headers)
        try:
            with self.client.open(req, timeout=9) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in (401,403):
                raise
            with exc:
                raise DhanAccessError(dhan_denial(exc,getattr(self,'plan','Unknown'))) from None

    def contracts(self, today):
        with build_opener().open(DHAN_MASTER, timeout=35) as response:
            return dhan_contracts(csv.DictReader(io.TextIOWrapper(response,encoding='utf-8-sig')),today)

    def history(self, token, end, oi=False, index=False, review=False, interval="FIVE_MINUTE"):
        if oi:
            return self.oi[(token,end)]
        start = end.replace(hour=9,minute=15)
        if index:
            self.oi.clear()
            if review:
                start -= timedelta(days=14)
        elif not review:
            start -= timedelta(days=7)
        payload = dict(securityId='13' if index else str(token),
                       exchangeSegment='IDX_I' if index else 'NSE_FNO',
                       instrument='INDEX' if index else 'FUTSTK',
                       interval=1 if interval=="ONE_MINUTE" else 5,oi=not index and not review,
                       fromDate=start.strftime('%Y-%m-%d %H:%M:%S'),
                       toDate=end.strftime('%Y-%m-%d %H:%M:%S'))
        raw = self.request('charts/intraday',payload)
        times = [datetime.fromtimestamp(int(t),IST) for t in raw['timestamp']]
        keys = ['open','high','low','close']
        if any(len(raw[k])!=len(times) for k in keys):
            raise ValueError('Incomplete history')
        volumes = raw.get('volume') or ([0]*len(times) if index else [])
        if not index and not review:
            self.oi[token,end] = [dict(time=t.isoformat(),oi=value) for t,value in
                zip(times,raw.get('open_interest') or [],strict=True) if end-2*STEP<=t<end]
        return [[t.isoformat(),*(raw[k][i] for k in keys),volumes[i] or 0]
                for i,t in enumerate(times) if t<end]

    def post(self, route, body):
        if route!='secure/angelbroking/market/v1/quote':
            raise ValueError('Unsupported quote request')
        result = self.request('marketfeed/quote',{'NSE_FNO':[int(t) for t in body['exchangeTokens']['NFO']]})
        return {'fetched':[dict(symbolToken=k,depth=v.get('depth',{}))
                           for k,v in result['data']['NSE_FNO'].items()]}


def stamp(s):
    # Python 3.10 requires a colon in numeric UTC offsets.
    s = re.sub(r'([+-][0-9]{2})([0-9]{2})$', r'\1:\2', s)
    t = datetime.fromisoformat(s.removesuffix('Z')+'+00:00' if s.endswith('Z') else s)
    return t.astimezone(IST) if t.tzinfo else t.replace(tzinfo=IST)


def candles(data, end, step=STEP):
    start = end.replace(hour=9, minute=15)
    bars = []
    prev = None
    for ts, *values in data:
        t = stamp(ts)
        if t >= end:
            continue
        o,h,l,c,v = map(float, values)
        if (not all(map(math.isfinite, (o,h,l,c,v))) or min(o,h,l,c)<=0 or
                h<max(o,c,l) or l>min(o,c,h) or v<0 or (prev and t<=prev)):
            raise ValueError()
        prev = t
        bars.append((t,o,h,l,c,v))
    day = [x for x in bars if x[0]>=start]
    if len(day)*step != end-start or any(x[0]!=start+i*step for i,x in enumerate(day)):
        raise ValueError('Missing session candles')
    return bars, day


def live_index(api, end):
    # Empty responses on both intervals retain the holiday review path.
    empty = True
    for minute in (False, True):
        try:
            options = {'interval':'ONE_MINUTE'} if minute else {}
            raw = api.history('99926000',end,index=True,**options)
            if not raw:
                continue
            empty = False
            rows = [list(r) for r in raw]
            for row in rows:
                if len(row)==6 and row[5] is None:
                    row[5] = 0  # Spot index volume is unused.
            if not minute:
                candles(rows,end)
                return rows, ''
            _, bars = candles(rows,end,timedelta(minutes=1))
            result = []
            for i in range(0,len(bars),5):
                group = bars[i:i+5]
                result.append([group[0][0].isoformat(),group[0][1],max(b[2] for b in group),
                               min(b[3] for b in group),group[-1][4],sum(b[5] for b in group)])
            candles(result,end)
            return result, ''
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,OSError) as exc:
            if blocked(exc) or api.stopped.is_set():
                raise
            empty = False
            reason = diagnostic(exc)
    return ([], '') if empty else ([], reason)


def directional_strength(bars, period=14):
    """Wilder ADX and direction. The common TR denominator cancels in DX."""
    plus = minus = total = adx = 0.0
    for i, (prev, cur) in enumerate(zip(bars, bars[1:]), 1):
        up, down = cur[2]-prev[2], prev[3]-cur[3]
        if i > period:
            plus -= plus/period
            minus -= minus/period
        plus += up if up > max(down, 0) else 0
        minus += down if down > max(up, 0) else 0
        if i < period:
            continue
        dx = 100*abs(plus-minus)/(plus+minus) if plus+minus else 0
        if i < 2*period:
            total += dx
            adx = total/period
        else:
            adx += (dx-adx)/period
    return adx, plus-minus


def recent_cross(day, direction):
    weighted = volume = 0
    offsets = []
    for _, _, high, low, close, size in day:
        weighted += (high+low+close)/3*size
        volume += size
        if not volume:
            continue
        offsets.append(direction*(close-weighted/volume))
    if len(offsets)<2 or offsets[-1]<=0:
        return False
    return any(x<=0 for x in offsets[-4:-1])


def one_way(day, direction):
    closes = [bar[4] for bar in day[-4:]]
    steps = [direction*(b-a) for a,b in zip(closes,closes[1:])]
    return (steps[-1]>0 and sum(x>0 for x in steps)>=2
            and sum(steps)>=0.60*sum(map(abs,steps)))


def signal(bars, day, tick, benchmark):
    if len(bars)<150 or len(day)<4 or not tick>0:
        return
    avg = mean(b[5] for b in bars[-21:-1])
    if avg<=0 or day[-1][5]<=2*avg:
        return
    vwap = sum(mean(b[2:5])*b[5] for b in day)/sum(b[5] for b in day)
    _,o,h,l,c,v = day[-1]
    high, low = max(x[2] for x in day[:3]), min(x[3] for x in day[:3])
    move = c/day[0][1]-1
    if move>max(0,benchmark) and c>max(high,vwap,o) and day[-2][4]<=high:
        side = 'LONG'
    elif move<min(0,benchmark) and c<min(low,vwap,o) and day[-2][4]>=low:
        side = 'SHORT'
    else:
        return
    direction = 1 if side=='LONG' else -1
    if not recent_cross(day,direction) or not one_way(day,direction):
        return
    adx, bias = directional_strength(bars[-150:])
    if adx<=25 or bias*direction<=0:
        return
    return dict(side=side, rv=v/avg, adx=adx, vwap=vwap, change=100*move,
                bars=[dict(t=int(t.timestamp()),o=o,h=h,l=l,c=c,v=v) for t,o,h,l,c,v in day])

def oi_change(data, end):
    values = {stamp(x['time']):float(x['oi']) for x in data}
    a,b = values[end-2*STEP],values[end-STEP]
    if 0<a<b and math.isfinite(b):
        return round(100*(b/a-1),3)


def scan(api, contracts, sectors, end, index_records=None, paused=""):
    base = dict(asof=end.strftime('%H:%M'), expires=(end+STEP).timestamp()*1000,
                total=len(contracts), rows=[], checked=0, errors=0)
    if paused:
        base.update(paused=True,market=[],sectors=[])
    else:
        publish(api,**base,status='Checking Nifty 50')
        _, idx = candles(index_records if index_records is not None else api.history('99926000',end,index=True),end)
        benchmark = idx[-1][4]/idx[0][1]-1
    groups = defaultdict(dict)
    candidates = []
    market = []
    for name,(expiry,token,tick) in contracts.items():
        if now()>=end+STEP:
            raise TimeoutError()
        try:
            bars, day = candles(api.history(token,end),end)
            market.append((name,100*(day[-1][4]/day[0][1]-1)))
            sector = sectors.get(name)
            if sector:
                groups[sector][name] = day[-1][4]/day[0][1]-1
            item = None if paused else signal(bars,day,tick,benchmark)
            if sector and item:
                candidates.append(dict(item,name=name,sector=sector,expiry=str(expiry)))
            base['checked'] += 1
        except Exception as exc:
            if blocked(exc) or api.stopped.is_set():
                raise
            base['errors'] += 1
            if base['errors']>=8 and not base['checked']:
                raise FeedError('futures · '+diagnostic(exc)) from exc
        if paused and (len(market)<2 or len(market)%10==0):
            base.update(market=list(market),sectors=[(k,sectors[k]) for k,_ in market if k in sectors])
        publish(api,**base,status=paused or 'Scanning futures')
    if paused:
        if now()>=end+STEP:
            raise TimeoutError()
        base.update(market=market,sectors=[(k,sectors[k]) for k,_ in market if k in sectors])
        publish(api,**base,status=paused)
        return
    picks = {'LONG': [], 'SHORT': []}
    for item in sorted(candidates,key=lambda x:-x['rv']):
        if now()>=end+STEP:
            raise TimeoutError()
        bucket = picks[item['side']]
        if len(bucket) >= 3:
            continue
        direction = 1 if item['side']=='LONG' else -1
        peers = [r for k,r in groups[item['sector']].items() if k!=item['name']]
        if len(peers)<2 or mean(peers)*direction<=0:
            continue
        try:
            change = oi_change(api.history(contracts[item['name']][1],end,oi=True),end)
        except DhanAccessError:
            raise
        except Exception:
            base['errors'] += 1
            continue
        if change is not None:
            bucket.append(dict(item,oi=change,ratio=item['rv']))
        if all(len(group)==3 for group in picks.values()):
            break
    if now()>=end+STEP:
        raise TimeoutError()
    rows = picks['LONG'] + picks['SHORT']
    if rows and hasattr(api,'post'):
        tokens = {contracts[r['name']][1]:r for r in rows}
        try:
            quotes = api.post('secure/angelbroking/market/v1/quote',
                              dict(mode='FULL',exchangeTokens={'NFO':list(tokens)}))
            for quote in quotes['fetched']:
                row = tokens[str(quote['symbolToken'])]
                depth = quote['depth']
                pair = [sum(int(x['quantity']) for x in depth[side][:5]
                            if float(x['price'])>0) for side in ('buy','sell')]
                if sum(pair)>0:
                    row['depth'] = pair
        except DhanAccessError:
            raise
        except (ValueError, KeyError, TypeError, OSError, OverflowError):
            pass  # The optional book is independent of the candle-based ranking.
    if now()>=end+STEP:
        raise TimeoutError()
    publish(api,**dict(base,rows=rows),market=market,sectors=[(k,sectors[k]) for k,_ in market if k in sectors],
                 status='Watchlist' if rows else ('Incomplete data' if base['errors']
                 else 'No matching setup'), mapped=len(contracts.keys() & sectors.keys()))


def live_window(t):
    return t.weekday() < 5 and 575 <= t.hour * 60 + t.minute < 900


def session_cutoff(t):
    # Review a common 09:15–15:30 window, never a partial day.
    close = t.replace(hour=15, minute=30, second=0, microsecond=0)
    return close if t >= close + timedelta(seconds=10) else close - timedelta(days=1)


def last_complete(api, cutoff):
    raw = api.history('99926000', cutoff, index=True, review=True)
    sessions = defaultdict(list)
    for row in raw or []:
        t = stamp(row[0])
        if t < cutoff and 555 <= t.hour * 60 + t.minute < 930:
            sessions[t.date()].append(row)
    for date in sorted(sessions, reverse=True):
        end = datetime.combine(date, cutoff.timetz())
        if not cutoff - timedelta(days=14) <= end <= cutoff:
            continue
        try:
            _, day = candles(sessions[date], end)
        except (ValueError, TypeError):
            continue
        return end, day
    raise ValueError('No complete index session')


def sector_names():
    req = Request(SECTORS, headers={'User-Agent':'Mozilla/5.0'})
    with build_opener().open(req, timeout=15) as f:
        return {x['Symbol']:x['Industry'] for x in csv.DictReader(
            io.TextIOWrapper(f,encoding='utf-8-sig')) if x['Industry'].strip()}


def review_session(api, t, holiday=False):
    cutoff = session_cutoff(t)
    publish(api, status='Finding last complete Nifty session', rows=[])
    end, index = last_complete(api, cutoff)
    label = 'Historical · '+end.strftime('%d %b %Y')+' · 09:15–15:30 IST'
    if holiday:
        label += ' · current session unavailable'
    charts = []
    sectors = {}
    market = []
    errors = 0
    total = 0

    def add(name, day, expiry=''):
        change = 100*(day[-1][4]/day[0][1]-1)
        charts.append(dict(symbol=name,expiry=expiry,change=change,
                           bars=[[int(ts.timestamp()),o,h,l,c,v] for ts,o,h,l,c,v in day]))
        if expiry:
            market.append((name, change))

    def send(message):
        publish(api, status=label+' · '+message, historical=True, rows=[],
                day=end.date().isoformat(), total=total, checked=len(market), errors=errors,
                market=list(market), charts=list(charts),
                sectors=[(k,sectors[k]) for k,_ in market if k in sectors])

    add('NIFTY',index)
    send('Loading contracts')
    try:
        contracts = api.contracts(end.date())
        total = len(contracts)
    except DhanAccessError:
        raise
    except Exception:
        send('Index only · futures master unavailable')
        return False
    try:
        sectors = sector_names()
    except DhanAccessError:
        raise
    except Exception:
        sectors = {}
    send('Loading futures')
    for i,(name,(expiry,token,_)) in enumerate(contracts.items(),1):
        if api.stopped.is_set() or (not holiday and live_window(now())) or session_cutoff(now())!=cutoff:
            return False
        try:
            records = api.history(token,end,review=True)
            _, day = candles(records,end)
            add(name,day,expiry.isoformat())
        except DhanAccessError:
            raise
        except (ValueError, TypeError, KeyError, IndexError, OSError, OverflowError):
            errors += 1
        if i==1 or i%25==0:
            send('Loading futures')
        if i>=12 and not market:
            break
    send('Session review' if market else 'Index only · check futures data access')
    # Brokers may publish the last candle a few minutes after the cutoff.
    if end < cutoff and cutoff.weekday()<5 and t-cutoff < timedelta(minutes=15):
        return False
    return bool(market)


def run(api):
    try:
        if getattr(api,'plan',None)=='Inactive':
            raise DhanAccessError('Dhan Data API inactive · Dhan Web → Profile → Get Trading & Data APIs → Data APIs · Reconnect after activation')
        scan_loop(api)
    except DhanAccessError as exc:
        if not api.stopped.is_set():
            publish(api,status=str(exc),rows=[],denied=True)
    except InterruptedError:
        return


def scan_loop(api):
    previous = loaded = reviewed = None
    retry_after = 0
    while not api.stopped.is_set():
        t = now()
        end = t.replace(minute=t.minute//5*5,second=0,microsecond=0)
        stage = 'market data'
        try:
            holiday = False
            if live_window(t):
                if end==previous or (t-end).total_seconds()<6:
                    api.stopped.wait(2)
                    continue
                previous = end
                stage = 'current Nifty candles'
                records, failure = live_index(api,end)
                holiday = not records and not failure
                if not holiday:
                    reviewed = None
                    retry_after = 0
                    if loaded!=t.date():
                        stage = 'contract master'
                        contracts = api.contracts(t.date())
                        stage = 'industry file'
                        sectors = sector_names()
                        if not contracts.keys() & sectors.keys():
                            raise ValueError()
                        loaded = t.date()
                    stage = 'live scan'
                    paused = 'Nifty unavailable · '+failure+' · picks paused' if failure else ''
                    scan(api, contracts, sectors, end, records, paused)
            if holiday or not live_window(t):
                key = (session_cutoff(t),holiday)
                if key!=reviewed and time.monotonic()>=retry_after:
                    stage = 'historical candles'
                    if review_session(api,t,holiday):
                        reviewed = key
                    else:
                        retry_after = time.monotonic()+300
        except DhanAccessError:
            raise
        except Exception as exc:
            if api.stopped.is_set():
                return
            reviewed = None
            retry_after = time.monotonic()+120 if stage=='historical candles' else 0
            publish(api,status='Unavailable · '+stage+' · '+diagnostic(exc)+' · check data access and session',rows=[])
        api.stopped.wait(2)


def session():
    with LOCK:
        return dict(STATE,broker=ACTIVE.name if ACTIVE else None)


def switch(api):
    global ACTIVE, STATE
    with LOCK:
        if ACTIVE:
            ACTIVE.stopped.set()
        ACTIVE = api
        STATE = dict(status='Preparing instruments' if api else 'Choose Angel One or Dhan to connect',rows=[])
        if api:
            threading.Thread(target=run,args=(api,),daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if (self.headers.get('Host')!=SITE or self.headers.get('Origin')!='http://'+SITE
                or self.headers.get('Content-Type')!='application/json'
                or self.path not in ('/connect','/disconnect')):
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length','0'))
            if not 0<size<=8192:
                raise ValueError()
            payload = json.loads(self.rfile.read(size))
            if self.path=='/disconnect':
                switch(None)
            else:
                cls = {'angel':Broker,'dhan':Dhan}[payload['broker']]
                if any(not isinstance(v,str) or not v.strip() or '\n' in v or '\r' in v
                       for v in payload.values()):
                    raise ValueError()
                switch(cls(payload))
            code = 204
        except Exception:
            code = 400
        self.send_response(code)
        self.send_header('Cache-Control','no-store')
        self.end_headers()


    def do_GET(self):
        if self.headers.get('Host')!=SITE or self.path not in ('/','/snapshot'):
            return self.send_error(404)
        snapshot = self.path=='/snapshot'
        payload = session() if snapshot else {}
        etag = '"'+payload['revision']+'"' if 'revision' in payload else None
        if etag and self.headers.get('If-None-Match')==etag:
            self.send_response(304)
            self.end_headers()
            return
        body = json.dumps(payload,allow_nan=False).encode() if snapshot else Path(
            __file__).with_name('scanner.html').read_bytes()
        self.send_response(200)
        if etag:
            self.send_header('ETag',etag)
        self.send_header('Content-Type', 'application/json' if snapshot else 'text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,*args):
        pass


if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8765),Handler) as server:
        print('Open http://'+SITE+' · Ctrl+C to stop')
        webbrowser.open('http://'+SITE)
        server.serve_forever()
