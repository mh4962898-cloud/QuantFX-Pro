"""Synthetic 09:40 IST feed recovery cases."""
from datetime import datetime, timedelta
from io import BytesIO
import threading
import unittest
from unittest.mock import Mock, patch
import scanner as s

END = datetime(2026,12,18,9,40,tzinfo=s.IST)


def rows(step):
    start = END - timedelta(minutes=25)
    return [[(start+timedelta(minutes=i)).strftime('%Y-%m-%dT%H:%M:%S%z'),
             100+i,102+i,99+i,101+i,0] for i in range(0,26,step)]


class Recovery(unittest.TestCase):
    def setUp(self):
        self.api = Mock(stopped=threading.Event())

    def test_minutes(self):
        self.api.history.side_effect = [TimeoutError(),rows(1)]
        bars, reason = s.live_index(self.api,END)
        self.assertFalse(reason)
        self.assertEqual(len(bars),5)
        self.assertEqual(bars[-1][1:],[120,126,119,125,0])
        self.assertEqual(self.api.history.call_args.kwargs['interval'],'ONE_MINUTE')

    @patch('scanner.now',return_value=END)
    @patch('scanner.signal')
    def test_gap_sector_only(self,signal,clock):
        self.api.history.side_effect = [rows(5)[1:],rows(1)[1:],rows(5)]
        bars, reason = s.live_index(self.api,END)
        self.assertTrue(reason)
        s.scan(self.api,{'ABC':(END.date(),'1',.05)},{'ABC':'Banks'},END,bars,reason)
        result = s.session()
        self.assertTrue(result['paused'])
        self.assertEqual(result['market'][0][0],'ABC')
        self.assertEqual(result['rows'],[])
        signal.assert_not_called()
        self.assertEqual(self.api.history.call_count,3)

    def test_auth(self):
        api = object.__new__(s.Broker)
        api.client, api.stopped, api.last, api.headers = Mock(), threading.Event(), 0, {}
        api.client.open.return_value=BytesIO(b'{"status":false,"errorcode":"AG8001","message":"secret"}')
        with self.assertRaisesRegex(s.FeedError,'^AG8001$'):
            s.live_index(api,END)
        api.client.open.assert_called_once()

    def test_empty(self):
        self.api.history.return_value=[]
        self.assertEqual(s.live_index(self.api,END),([],''))

    def test_null_volume(self):
        raw = rows(5)
        raw[0][-1]=None
        self.api.history.return_value=raw
        self.assertEqual(s.live_index(self.api,END)[0][0][-1],0)
        self.api.history.assert_called_once()

    def test_dhan(self):
        api = object.__new__(s.Dhan)
        api.oi = {}
        api.request = Mock(return_value=dict(timestamp=[],open=[],high=[],low=[],close=[]))
        s.live_index(api,END)
        self.assertEqual([call.args[1]['interval'] for call in api.request.call_args_list],[5,1])

class DhanAccess(unittest.TestCase):
    def test_deactive_profile_stops_before_market_data(self):
        with patch.object(s.Dhan,'request',return_value={'dhanClientId':'demo','dataPlan':'Deactive'}) as request:
            api = s.Dhan({'client':'demo','token':'fixture'})
            s.run(api)
            request.assert_called_once_with('profile')
            self.assertIn('inactive',s.session()['status'])
            self.assertEqual(s.session()['rows'],[])

    def test_denial_stops_without_retry_or_disclosing_payload(self):
        for raw,expected in [(b'{"errorCode":"DH-902","message":"secret"}','Data APIs access'),
                             (b'{"data":{"807":"secret"}}','fresh Dhan token'),
                             (b'secret','Data plan at login')]:
            with self.subTest(raw=raw), patch('scanner.now',return_value=END.replace(second=15)):
                with patch.object(s.Dhan,'request',return_value={'dhanClientId':'demo','dataPlan':'Active'}):
                    api=s.Dhan({'client':'demo','token':'fixture'})
                api.client=Mock()
                api.client.open.side_effect=s.HTTPError('https://example.invalid',401,'secret',{},BytesIO(raw))
                s.run(api)
                api.client.open.assert_called_once()
                result=s.session()
                self.assertTrue(result['denied'])
                self.assertIn(expected,result['status'])
                self.assertNotIn('secret',str(result))
                self.assertEqual(result['rows'],[])
