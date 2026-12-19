"""Refresh exact-lot evidence for rolling listings before publication.

The collector owns the historical record; this check updates only availability
evidence on otherwise eligible current rows. Failed checks never manufacture
availability or advance an evidence timestamp.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, parse_qs

import requests
from lxml import html
from board_presentation import verified_undated_available
from source_reconciliation import reconcile

HOSTS = {'iamsold': 'www.iamsold.co.uk', 'BidX1': 'bidx1.com'}


def exact_status(source, document):
    tree = html.fromstring(document)
    def by_class(name):
        return tree.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' "+name+" ')]")
    if source == 'iamsold':
        nodes = by_class('c__property__status')
        return ' '.join(nodes[0].text_content().upper().split()) if nodes else None
    if source == 'BidX1':
        if any(re.search(r'\b(?:sold|withdrawn|postponed|auction ended)\b', node.text_content(), re.I) for node in by_class('bidding-card')):
            return None
        for link in by_class('call-to-action-button'):
            if ('auction-button' in link.get('class','').split()
                    and link.tag == 'a' and link.get('href')
                    and ' '.join(link.text_content().split()).lower() == 'make an offer'
                    and parse_qs(urlsplit(link.get('href')).query).get('action') == ['buy_now']):
                return 'AVAILABLE'
    return None


def check(row):
    source, url = row['source'], row['url']
    try:
        requested = urlsplit(url)
        if requested.scheme != 'https' or requested.hostname != HOSTS[source]:
            return None, 'unverified host'
        response = requests.get(url, timeout=(8, 20))
        response.raise_for_status()
        actual = urlsplit(response.url)
        if actual.hostname != requested.hostname or actual.path.rstrip('/') != requested.path.rstrip('/'):
            return None, 'listing redirected'
        status = exact_status(source, response.content)
        return status, None if status else 'no exact availability indicator'
    except Exception as exc:
        return None, str(exc)


def main():
    path = Path('data/properties.json')
    snapshot = json.loads(path.read_text(encoding='utf-8'))
    candidates = [row for row in snapshot['properties']
                  if row.get('source') in HOSTS
                  and row.get('status') == 'CURRENT'
                  and not row.get('auction_date') and not row.get('date')
                  and not verified_undated_available(row)]
    results = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for row, (status, error) in zip(candidates, pool.map(check, candidates)):
            source = row['source']
            stats = results.setdefault(source, {'checked': 0, 'confirmed': 0, 'not_confirmed': 0})
            stats['checked'] += 1
            if status:
                row['source_availability'] = status
                row['availability_checked_at'] = datetime.now(timezone.utc).isoformat()
            if status and verified_undated_available(row):
                stats['confirmed'] += 1
            else:
                stats['not_confirmed'] += 1
            if error:
                print('ROLLING_AVAILABILITY_UNCONFIRMED', row['url'], error)
    snapshot['source_reconciliation'] = reconcile(snapshot)
    path.write_text(json.dumps(snapshot, indent=2), encoding='utf-8')
    print('ROLLING_AVAILABILITY_VERIFICATION', json.dumps(results, sort_keys=True))


if __name__ == '__main__':
    main()
