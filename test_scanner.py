import unittest
from unittest.mock import patch
import scanner as s

end = s.datetime(2026,12,18,9,35,tzinfo=s.IST)
def fixture(d=1):
    data = []
    for i in range(150):
        t = end.replace(hour=9,minute=15)-s.timedelta(days=2-i//75)+i%75*s.STEP
        price = 100+(i-149)*.05*d
        data.append([t.isoformat(),price,price+.5,price-.5,price,100])
    for i,delta in enumerate((-.2,.2,.5,3)):
        c=100+d*delta
        data.append([(end-(4-i)*s.STEP).isoformat(),100,max(100,c)+.5,
                     min(100,c)-.5,c,250 if i==3 else 100])
    return data

class Checks(unittest.TestCase):
    def test_both_directions(self):
        for d in (1,-1):
            bars,day=s.candles(fixture(d),end)
            r=s.signal(bars,day,.05,d*.01)
            self.assertEqual(r['side'],'LONG' if d==1 else 'SHORT')
            self.assertEqual(r['rv'],2.5)
            self.assertNotIn("entry",r)
            self.assertIsNone(s.signal(bars,day,.05,d*.04))

    def test_missing_and_unclosed(self):
        with self.assertRaises(ValueError):
            s.candles(fixture()[:-1],end)
        self.assertEqual(len(s.candles(fixture()+[[end.isoformat(),1,2,1,1,2]],end)[1]),4)

    def test_low_volume(self):
        data=fixture()
        data[-1][-1]=200
        self.assertIsNone(s.signal(*s.candles(data,end),.05,1))

    def test_sideways_and_direction(self):
        for d in (1,-1):
            bars,day=s.candles(fixture(d),end)
            strength,bias=s.directional_strength(bars[:150])
            self.assertAlmostEqual(strength,100)
            self.assertGreater(bias*d,0)
            flat=[(b[0],100,101,99,100,100) for b in bars[:-4]]
            self.assertIsNone(s.signal(flat+day,day,.05,0))
            with patch('scanner.directional_strength',return_value=(25,d)):
                self.assertIsNone(s.signal(bars,day,.05,0))
            with patch('scanner.directional_strength',return_value=(40,-d)):
                self.assertIsNone(s.signal(bars,day,.05,0))
            self.assertIsNone(s.signal(bars[-149:],day,.05,0))

    def test_vwap_already_above(self):
        data=fixture()
        data[-4][4]=100.1
        bars,day=s.candles(data,end)
        self.assertFalse(s.recent_cross(day,1))
        self.assertIsNone(s.signal(bars,day,.05,0))

    def test_choppy_move(self):
        day=[(None,0,0,0,x,0) for x in (100,102,99,103)]
        self.assertFalse(s.one_way(day,1))

    def test_expiry(self):
        rows=[dict(name='X',exch_seg='NFO',instrumenttype='FUTSTK',expiry=x,token=i,tick_size='5')
              for i,x in enumerate(['17DEC2026','26JAN2027','29DEC2026'])]
        self.assertEqual(s.instruments(rows,end.date())['X'][1: ],('2',.05))

    @patch('scanner.now',return_value=end)
    def test_top_three_and_falling_oi(self,_):
        class Fake:
            def history(self,token,end,oi=False,index=False):
                if oi:
                    return [dict(time=(end-i*s.STEP).isoformat(),oi=v)
                            for i,v in [(2,100),(1,90 if token=='5' else 102)]]
                data=fixture()
                if index:
                    data[-1][4]=101
                else:
                    data[-1][-1]+=int(token)*10
                return data
        contracts={str(i):(end.date(),str(i),.05) for i in range(6)}
        s.scan(Fake(),contracts,dict.fromkeys(contracts,'Banks'),end)
        self.assertEqual([x['name'] for x in s.STATE['rows']],['4','3','2'])
        with self.assertRaises(TimeoutError):
            s.scan(Fake(),contracts,dict.fromkeys(contracts,'Banks'),end-s.STEP)
        self.assertFalse(s.STATE['rows'])

    @patch('scanner.now',return_value=end)
    def test_independent_lists(self,_):
        class Fake:
            def history(self,token,end,oi=False,index=False):
                if oi:
                    return [dict(time=(end-i*s.STEP).isoformat(),oi=102-i) for i in (2,1)]
                if index:
                    data=fixture()
                    data[-1][4]=101
                    return data
                data=fixture(1 if token[0]=='L' else -1)
                data[-1][-1]+=int(token[1:])+(100 if token[0]=='L' else 0)
                return data
        contracts={k:(end.date(),k,.05) for k in ('L1','L2','L3','L4','S1','S2','S3','S4')}
        groups={k:k[0] for k in contracts}
        s.scan(Fake(),contracts,groups,end)
        self.assertEqual([r['name'] for r in s.STATE['rows']],['L4','L3','L2','S4','S3','S2'])
        for r in s.STATE['rows']:
            self.assertEqual(len(r['bars']),4)
            self.assertGreater(r['ratio'],2)
            self.assertGreater(r['adx'],25)
            self.assertGreater(r['oi'],0)
            self.assertFalse({'entry','stop','target'} & r.keys())
        self.assertEqual(len(s.STATE['market']),8)

if __name__=='__main__':
    unittest.main()
