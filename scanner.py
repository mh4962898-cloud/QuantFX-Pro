"""Local, read-only Angel One futures scanner. Python 3.10+."""
import csv
import getpass
import io
import json
import math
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
from urllib.request import Request, build_opener, HTTPRedirectHandler

IST = timezone(timedelta(hours=5, minutes=30))
STEP = timedelta(minutes=5)
SITE = '127.0.0.1:8765'
MASTER = 'https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json'
SECTORS = 'https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv'
API = 'https://apiconnect.angelone.in/rest/'
STATE = dict(status='Preparing instruments', rows=[])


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


class Broker:
    def __init__(self):
        self.client = build_opener(NoRedirect)
        self.last = 0
        with socket.create_connection(('apiconnect.angelone.in', 443), timeout=10) as s:
            local = s.getsockname()[0]
        public = input('Your public IPv4 for SmartAPI headers: ').strip()
        self.headers = {
            'X-ClientLocalIP': local, 'X-ClientPublicIP': public,
            'X-MACAddress': ':'.join(f'{b:02x}' for b in uuid.getnode().to_bytes(6,'big')),
            'X-UserType': 'USER', 'X-SourceID': 'WEB', 'Accept': 'application/json',
            'Content-Type': 'application/json', 'X-PrivateKey': getpass.getpass('SmartAPI key: ')}
        login = self.post('auth/angelbroking/user/v1/loginByPassword', {
            'clientcode': input('Angel One client ID: ').strip(),
            'password': getpass.getpass('PIN: '), 'totp': getpass.getpass('Current TOTP: ')})
        self.headers['Authorization'] = 'Bearer ' + login['jwtToken'].removeprefix('Bearer ')

    def post(self, route, body):
        time.sleep(max(0, self.last + .55 - time.monotonic()))
        self.last = time.monotonic()
        req = Request(API + route, json.dumps(body).encode(), self.headers)
        with self.client.open(req, timeout=8) as response:
            obj = json.load(response)
        if not obj.get('status'):
            raise ValueError('SmartAPI rejected request')
        return obj['data']

    def history(self, token, end, oi=False, index=False):
        start = end.replace(hour=9, minute=15)
        if not oi and not index and end-start < 21*STEP:
            start -= timedelta(days=7)
        return self.post('secure/angelbroking/historical/v1/' +
                         ('getOIData' if oi else 'getCandleData'), {
            'exchange': 'NSE' if index else 'NFO', 'symboltoken': token,
            'interval': 'FIVE_MINUTE', 'fromdate': start.strftime('%Y-%m-%d %H:%M'),
            'todate': (end-timedelta(minutes=1)).strftime('%Y-%m-%d %H:%M')})


def stamp(s):
    t = datetime.fromisoformat(s)
    return t.astimezone(IST) if t.tzinfo else t.replace(tzinfo=IST)


def candles(data, end):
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
    if len(day)*STEP != end-start or any(x[0]!=start+i*STEP for i,x in enumerate(day)):
        raise ValueError('Missing session candles')
    return bars, day


def signal(bars, day, tick, benchmark):
    if len(bars)<21 or len(day)<4 or not tick>0:
        return
    avg = mean(b[5] for b in bars[-21:-1])
    if avg<=0 or day[-1][5]<2*avg:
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
    return dict(side=side, rv=v/avg)

def oi_change(data, end):
    values = {stamp(x['time']):float(x['oi']) for x in data}
    a,b = values[end-2*STEP],values[end-STEP]
    if 0<a<b and math.isfinite(b):
        return round(100*(b/a-1),3)


def scan(api, contracts, sectors, end):
    global STATE
    base = dict(asof=end.strftime('%H:%M'), expires=(end+STEP).timestamp()*1000,
                total=len(contracts), rows=[], checked=0, errors=0)
    STATE = dict(base,status='Checking Nifty 50')
    _, idx = candles(api.history('99926000',end,index=True),end)
    benchmark = idx[-1][4]/idx[0][1]-1
    groups = defaultdict(dict)
    candidates = []
    for name,(expiry,token,tick) in contracts.items():
        if now()>=end+STEP:
            raise TimeoutError()
        try:
            bars, day = candles(api.history(token,end),end)
            sector = sectors.get(name)
            if sector:
                groups[sector][name] = day[-1][4]/day[0][1]-1
            item = signal(bars,day,tick,benchmark)
            if sector and item:
                candidates.append(dict(item,name=name,sector=sector,expiry=str(expiry)))
            base['checked'] += 1
        except Exception:
            base['errors'] += 1
        STATE = dict(base,status='Scanning futures')
        if base['errors']>=8 and not base['checked']:
            raise ValueError()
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
        except Exception:
            base['errors'] += 1
            continue
        if change is not None:
            bucket.append(dict(name=item['name'],side=item['side'],expiry=item['expiry']))
        if all(len(group)==3 for group in picks.values()):
            break
    if now()>=end+STEP:
        raise TimeoutError()
    rows = picks['LONG'] + picks['SHORT']
    STATE = dict(base,status='Watchlist' if rows else ('Incomplete data' if base['errors']
                 else 'No matching setup'),rows=rows, mapped=len(contracts.keys() & sectors.keys()))


def run(api):
    global STATE
    previous = None
    loaded = None
    while True:
        t = now()
        end = t.replace(minute=t.minute//5*5,second=0,microsecond=0)
        if t.weekday()>=5 or not 575<=end.hour*60+end.minute<900:
            STATE = dict(status='Outside scan hours · 09:35–15:00 IST', rows=[])
        elif end!=previous and (t-end).total_seconds()>=6:
            previous = end
            try:
                if loaded!=t.date():
                    with build_opener().open(MASTER, timeout=25) as f:
                        contracts = instruments(json.load(f),t.date())
                    with build_opener().open(Request(SECTORS, headers={'User-Agent':'Mozilla/5.0'}),timeout=15) as f:
                        sectors = {x['Symbol']:x['Industry'] for x in csv.DictReader(
                            io.TextIOWrapper(f,encoding='utf-8-sig')) if x['Industry'].strip()}
                    if not contracts.keys() & sectors.keys():
                        raise ValueError()
                    loaded = t.date()
                scan(api, contracts, sectors, end)
            except Exception:
                STATE = dict(status='Data unavailable · check session, sources or holiday',rows=[])
        time.sleep(2)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host')!=SITE or self.path not in ('/','/snapshot'):
            return self.send_error(404)
        snapshot = self.path=='/snapshot'
        body = json.dumps(STATE,allow_nan=False).encode() if snapshot else Path(
            __file__).with_name('scanner.html').read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json' if snapshot else 'text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,*args):
        pass


if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8765),Handler) as server:
        try:
            broker = Broker()
        except Exception:
            raise SystemExit('Login failed. Check network, SmartAPI app access, IP, PIN and current TOTP.')
        threading.Thread(target=run,args=(broker,),daemon=True).start()
        print('Open http://'+SITE+' · Ctrl+C to stop')
        webbrowser.open('http://'+SITE)
        server.serve_forever()
