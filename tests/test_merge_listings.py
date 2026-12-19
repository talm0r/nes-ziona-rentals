import copy
import sys
import unittest
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from merge_listings import merge_database

NOW=datetime.fromisoformat('2026-12-19T23:30:00+00:00')

def candidate(source='yad2', ident='A', **changes):
    row={'source':source,'source_id':ident,'url':f'https://example.com/{source}/{ident}',
         'rooms':3,'price_ils_month':6000,'street':'הדרור 5','title':'דירה להשכרה','summary':'דירה בקומה השנייה.'}
    row.update(changes)
    return row


def baseline(*rows):
    latest={'criteria':{'city':'נס ציונה'},'listings':[]}
    db,_=merge_database(latest,list(rows),datetime.fromisoformat('2026-12-18T08:00:00+02:00'))
    return db


class MergeTest(unittest.TestCase):
    def test_same_source_id_updates_seen_and_fills_null_only(self):
        old=baseline(candidate(floor=None,title='ישן'))
        copy_before=copy.deepcopy(old)
        new,log=merge_database(old,[candidate(floor=2,title='חדש',price_ils_month=6100)],NOW)
        row=new['listings'][0]
        self.assertEqual((row['floor'],row['title'],row['price_ils_month']), (2,'ישן',6000))
        self.assertEqual(row['last_seen'],'2026-12-20')
        self.assertEqual(log['commit_message'],'instinct: +0 listings 2026-12-20')
        self.assertEqual(row['duplicate_urls'],[])
        self.assertEqual(old,copy_before)

    def test_matching_public_phone_and_different_street(self):
        old=baseline(candidate(phone='050-5550199'))
        incoming=candidate('madlan','B',street='רחוב אחר',phone='+972 50-5550199')
        new,log=merge_database(old,[incoming],NOW)
        self.assertEqual(log['merged'],1)
        self.assertEqual(new['listings'][0]['duplicate_urls'],[incoming['url']])
        repeat,_=merge_database(new,[incoming],NOW)
        self.assertEqual(repeat['listings'][0]['duplicate_urls'],[incoming['url']])

    def test_same_street_rooms_and_price_no_phone(self):
        old=baseline(candidate())
        new,log=merge_database(old,[candidate('madlan','B',street='רחוב  הדרור 5')],NOW)
        self.assertEqual((len(new['listings']),log['merged']), (1,1))

    def test_no_false_match_on_unknown_price_or_phone(self):
        old=baseline(candidate(price_ils_month=None,phone=None))
        new,log=merge_database(old,[candidate('madlan','B',price_ils_month=None,phone=None)],NOW)
        self.assertEqual((len(new['listings']),log['added']), (2,1))

    def test_ambiguous_two_existing_matches_are_held(self):
        # One record matches the phone key and a different one matches the street key.
        old=baseline(candidate(phone='050-5550111'),candidate('other','B',street='דקל 2',phone='050-5550112'))
        new,log=merge_database(old,[candidate('madlan','C',street='דקל 2',phone='050-5550111')],NOW)
        self.assertEqual(len(log['held']),1)
        self.assertEqual(new['listings'],old['listings'])

    def test_retry_recomputes_against_muse_changes(self):
        old=baseline(candidate())
        incoming=candidate('madlan','B',floor=3,status={'irrelevant':False})
        staged,_=merge_database(old,[incoming],NOW)
        after_muse=copy.deepcopy(old)
        after_muse['listings'][0]['status'].update(irrelevant=True,favorite=True,contacted=True)
        after_muse['listings'].append(baseline(candidate('marketplace','M',street='התות 6'))['listings'][0])
        retried,log=merge_database(after_muse,[incoming],NOW)
        self.assertEqual(len(staged['listings']),1)
        self.assertEqual(len(retried['listings']),2)
        self.assertEqual(retried['listings'][0]['status'],after_muse['listings'][0]['status'])
        self.assertEqual(retried['listings'][1],after_muse['listings'][1])
        self.assertEqual(log['merged'],1)

    def test_rejects_out_of_scope_or_malformed_rows(self):
        for values in ({'rooms':2},{'rooms':4.5},{'price_ils_month':7001},{'price_ils_month':True},
                       {'url':'ftp://example.com/listing'},{'phone':'not a phone'}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                merge_database(baseline(),[candidate(**values)],NOW)

    def test_new_row_schema_and_default_status(self):
        db,_=merge_database(baseline(),[candidate(status={'favorite':True},price_ils_month=None)],NOW)
        row=db['listings'][0]
        self.assertEqual(row['status'],{'irrelevant':False,'favorite':False,'contacted':False})
        self.assertIsNone(row['phone'])
        self.assertIsNone(row['price_ils_month'])
        self.assertEqual(row['first_seen'],'2026-12-20')


if __name__=='__main__':
    unittest.main()
