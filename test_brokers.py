import json
import threading
import unittest
from datetime import datetime
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen, Request
import scanner as s


class BrokerChecks(unittest.TestCase):
    def test_dhan_instruments(self):
        common = dict(EXCH_ID='NSE', SEGMENT='D', INSTRUMENT='FUTSTK',
                      UNDERLYING_SYMBOL='ABC', TICK_SIZE='0.05')
        rows = [dict(common, SM_EXPIRY_DATE=day, SECURITY_ID=str(i))
                for i,day in enumerate(['2026-10-30','2026-12-28','2026-11-24'])]
        today = datetime(2026,11,1).date()
        self.assertEqual(s.dhan_contracts(rows,today)['ABC'][1:],('2',0.05))

    @patch.object(s.Dhan,'request')
    def test_dhan_profile_candles_and_oi(self,request):
        request.return_value={'dhanClientId':'fixture'}
        api=s.Dhan(dict(client='fixture',token='fictional'))
        end=datetime(2026,12,18,10,tzinfo=s.IST)
        ts=[(end-n*s.STEP).timestamp() for n in [2,1,0]]
        request.return_value=dict(timestamp=ts,open=[10]*3,high=[11]*3,
             low=[9]*3,close=[10]*3,volume=[200]*3,open_interest=[100,110,77])
        self.assertEqual(len(api.history('4',end)),2)
        args=request.call_args.args[1]
        self.assertEqual((args['exchangeSegment'],args['instrument']),('NSE_FNO','FUTSTK'))
        self.assertEqual(s.oi_change(api.history('4',end,oi=True),end),10)
        self.assertEqual(request.call_count,2)
        api.history('ignored',end,index=True)
        self.assertEqual(request.call_args.args[1]['securityId'],'13')

    @patch.object(s.Dhan,'request',return_value={'dhanClientId':'different'})
    def test_wrong_account(self,_):
        with self.assertRaises(ValueError):
            s.Dhan(dict(client='fixture',token='fictional'))

    def test_local_auth(self):
        class Fake:
            name='Dhan'
            def __init__(self,payload):
                self.stopped=threading.Event()
        with s.ThreadingHTTPServer(('127.0.0.1',0),s.Handler) as server, patch.object(
                s,'SITE','127.0.0.1:'+str(server.server_port)), patch.object(
                s,'Dhan',Fake),patch.object(s,'run',lambda api:None):
            url='http://'+s.SITE
            threading.Thread(target=server.serve_forever,daemon=True).start()
            def post(path,origin):
                payload=json.dumps(dict(broker='dhan',token='fictional')).encode()
                return urlopen(Request(url+path,payload,{'Content-Type':'application/json',
                                                       'Origin':origin}),timeout=2).status
            try:
                with self.assertRaises(HTTPError) as error:
                    post('/connect','https://example.org')
                self.assertEqual(error.exception.code,403)
                self.assertEqual(post('/connect',url),204)
                previous=s.ACTIVE
                with urlopen(url+'/snapshot') as f:
                    status=json.load(f)
                self.assertEqual(status['broker'],'Dhan')
                self.assertNotIn('fictional',str(status))
                self.assertEqual(post('/disconnect',url),204)
                self.assertIsNone(s.session()['broker'])
                with self.assertRaises(InterruptedError):
                    s.publish(previous,rows=['old'])
                self.assertEqual(s.session()['rows'],[])
            finally:
                s.switch(None)
                server.shutdown()
