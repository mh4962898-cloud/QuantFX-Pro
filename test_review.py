"""Historical review regression tests. All prices are synthetic."""
import threading
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta
import scanner as s

T = datetime(2026,12,18,8,48,tzinfo=s.IST)
Y = T - timedelta(days=1)


def history(day):
    start = day.replace(hour=9,minute=15)
    return [[(start+i*s.STEP).isoformat(),100,102,99,101,100] for i in range(75)]


class Feed:
    def __init__(self):
        self.stopped = threading.Event()

    def history(self, token, end, index=False, review=False):
        if not review:
            raise AssertionError('Review must use historical candles only')
        if index:
            return history(Y)+history(T)[:3]
        return history(Y) if token=='A' else history(Y)[:-1]

    def contracts(self, date):
        return {x:(T.date(),x,.05) for x in ('A','B')}


class ReviewTests(unittest.TestCase):
    def test_boundary(self):
        self.assertFalse(s.live_window(T.replace(hour=9,minute=34)))
        self.assertTrue(s.live_window(T.replace(hour=9,minute=35)))
        self.assertFalse(s.live_window(T.replace(hour=15,minute=0)))
        self.assertEqual(s.session_cutoff(T.replace(hour=15,minute=15)).date(),Y.date())
        self.assertEqual(s.session_cutoff(T.replace(hour=15,minute=31)).date(),T.date())

    def test_holiday_and_incomplete_sessions(self):
        class Holidays:
            def history(self,*args,**kwargs):
                return history(Y-timedelta(days=1))+history(Y)[:-1]
        end,bars=s.last_complete(Holidays(),s.session_cutoff(T+timedelta(days=3)))
        self.assertEqual(end.date(),(Y-timedelta(days=1)).date())
        self.assertEqual(len(bars),75)
        with patch.object(Holidays,'history',return_value=[]):
            with self.assertRaises(ValueError):
                s.last_complete(Holidays(),s.session_cutoff(T))

    @patch('scanner.sector_names',return_value={'A':'Banks'})
    @patch('scanner.now',return_value=T)
    def test_no_signals_partial_coverage(self,*args):
        self.assertTrue(s.review_session(Feed(),T))
        result=s.session()
        self.assertTrue(result['historical'])
        self.assertEqual(result['rows'],[])
        self.assertEqual(result['day'],'2026-12-17')
        self.assertEqual(result['errors'],1)
        self.assertEqual([x['symbol'] for x in result['charts']],['NIFTY','A'])
        self.assertAlmostEqual(result['market'][0][1],1)
        self.assertEqual(len(result['charts'][1]['bars']),75)

    @patch('scanner.sector_names',return_value={})
    @patch('scanner.now',return_value=T.replace(hour=9,minute=35))
    def test_stop_at_live_window(self,*args):
        self.assertFalse(s.review_session(Feed(),T))
        self.assertEqual(s.session()['market'],[])

    def test_dhan_history_does_not_require_oi(self):
        with patch.object(s.Dhan,'request',return_value={'dhanClientId':'test'}) as req:
            api=s.Dhan(dict(client='test',token='fake'))
            req.return_value=dict(timestamp=[int(Y.timestamp())],open=[1],high=[2],
                                  low=[1],close=[2],volume=[50])
            api.history('123',s.session_cutoff(T),review=True)
            self.assertFalse(req.call_args.args[1]['oi'])
            self.assertTrue(req.call_args.args[1]['fromDate'].endswith('09:15:00'))
            api.history('index',s.session_cutoff(T),index=True,review=True)
            self.assertTrue(req.call_args.args[1]['fromDate'].startswith('2026-12-03'))

    def test_angel_window(self):
        api=s.Broker.__new__(s.Broker)
        with patch.object(api,'post',return_value=[]) as req:
            api.history('123',s.session_cutoff(T),review=True)
            route,params=req.call_args.args
            self.assertTrue(route.endswith('getCandleData'))
            self.assertEqual(params['fromdate'],'2026-12-17 09:15')
            self.assertEqual(params['todate'],'2026-12-17 15:29')
