import unittest
import monitor as w

class TestWatch(unittest.TestCase):
    def setUp(self):
        self.s=w.initial()
        self.codes=list(self.s['rows'])
    def test_baseline(self):
        self.assertEqual(len(w.INITIAL),49)
        self.assertEqual(len(self.codes),51)
        self.assertNotIn('CN',self.codes)
        self.assertNotIn('MO',self.codes)
    def test_progression(self):
        results={'tracker':self.codes+['MY'],'guide':self.codes}
        self.assertEqual(len(w.collect(self.s,results,1)),1)
        self.assertEqual(self.s['rows']['MY']['level'],1)
        self.assertFalse(w.collect(self.s,results,2))
        results['guide']=results['tracker']
        self.assertEqual(len(w.collect(self.s,results,3)),1)
        self.assertEqual(self.s['rows']['MY']['level'],2)
        results['news']=w.parse('news','<rss><channel><item><title>Muse Is Now Available in Malaysia: Test</title><link>https://about.fb.com/example/</link></item></channel></rss>')
        self.assertEqual(len(w.collect(self.s,results,4)),1)
        self.assertEqual(self.s['rows']['MY']['level'],3)
        self.assertFalse(w.collect(self.s,results,5))
    def test_outage(self):
        r={'meta':ValueError('offline')}
        self.assertEqual([len(w.collect(self.s,r,i)) for i in range(4)],[0,0,1,0])
        self.assertEqual(len(self.s['rows']),51)
        self.assertRaises(ValueError,w.parse,'guide','<p>unavailable</p>')
    def test_feature(self):
        for title in ['Muse on AI glasses is now available in Malaysia','New Muse features','Muse Network: Connect Your Muses']:
            news=w.parse('news',f'<rss><channel><item><title>{title}</title><link>https://about.fb.com/test/</link></item></channel></rss>')
            w.collect(self.s,{'news':news},1)
        self.assertNotIn('MY',self.s['rows'])

    def test_timeline(self):
        w.collect(self.s, {}, 1800000000)
        rows=self.s['rows']
        self.assertEqual(set(w.DATES),set(rows))
        self.assertEqual(len(set(r['opened'] for r in rows.values())),12)
        self.assertEqual(rows['TW']['opened'],'2026-12-10')
        self.assertEqual(rows['IN']['opened'],'2026-12-16')
        self.assertEqual(rows['IL']['opened'],'2026-12-17')
        r={'tracker':{'MY':'2026-12-25','TH':'invalid'},'guide':['MY','TH']}
        w.collect(self.s,r,1800000000)
        self.assertEqual(rows['MY']['opened'],'2026-12-25')
        self.assertNotIn('opened',rows['TH'])
        w.collect(self.s,{'meta':['MY'],'tracker':ValueError('offline')},1800000001)
        self.assertEqual(rows['MY']['opened'],'2026-12-25')
