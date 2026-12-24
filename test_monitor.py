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
    def test_cleanup(self):
        self.s['checks']['obsolete']={'errors':4}
        self.s['events']=[{'text':'旧来源 连续三次检查失败','url':'https://old.example/'},
                          {'text':'Meta 已公告 · 印度','url':w.INDIA}]
        w.collect(self.s,{},1)
        self.assertEqual(self.s['checks'],{})
        self.assertEqual([e['url'] for e in self.s['events']],[w.INDIA])
        self.assertEqual(len(self.s['rows']),51)
    def test_progression(self):
        xml = """<rss><channel><item><title>Muse Is Now Available in Malaysia</title>
        <link>https://about.fb.com/news/test/</link><description>Available from today</description>
        <pubDate>Thu, 24 Dec 2026 09:00:00 GMT</pubDate></item></channel></rss>"""
        results={'news':w.parse('news',xml)}
        self.assertEqual(len(w.collect(self.s,results,1)),1)
        self.assertFalse(w.collect(self.s,results,2))
        self.assertEqual(self.s['rows']['MY']['level'],3)
        self.assertEqual(self.s['rows']['MY']['opened'],'2026-12-24')
    def test_outage(self):
        r={'news':ValueError('offline')}
        self.assertEqual([len(w.collect(self.s,r,i)) for i in range(4)],[0,0,1,0])
        self.assertEqual(len(self.s['rows']),51)
        self.assertRaises(ValueError,w.parse,'unknown','<p>unavailable</p>')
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
