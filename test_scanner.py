import unittest
from unittest.mock import patch
import scanner as s

end = s.datetime(2026,12,18,9,35,tzinfo=s.IST)
def fixture(d=1):
    data = [[(end-i*s.STEP).isoformat(),100,101,99,100,100] for i in range(21,0,-1)]
    for i in range(17):
        data[i][0] = (end-s.timedelta(days=1)+i*s.STEP).isoformat()
    data[-1][1:] = [100,104,96,100+3*d,250]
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
        data[-1][-1]=199
        self.assertIsNone(s.signal(*s.candles(data,end),.05,1))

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
            self.assertEqual(set(r),{'name','side','expiry'})

if __name__=='__main__':
    unittest.main()
