"""Catalogue visibility and availability are distinct concepts."""
from datetime import date, datetime, timezone
import re
from urllib.parse import parse_qs, urlparse

UNAVAILABLE = {'SOLD', 'SOLD PRIOR', 'WITHDRAWN', 'WITHDRAWN PRIOR', 'POSTPONED', 'SOLD AFTER', 'SOLD POST'}


def catalogue_status(row):
    status = str(row.get('status') or '').strip().upper().replace('_', ' ')
    return status if status in UNAVAILABLE else None


def withdrawn_row(row):
    return catalogue_status(row) in {'WITHDRAWN', 'WITHDRAWN PRIOR'}


def searchable_catalogue_row(row, *, in_current_catalogue=True, today=None):
    """Live search excludes unavailable lots; historical records remain accessible."""
    return (in_current_catalogue and not row.get('archived_listing')
            and available_row(row, today))


def verified_post_auction_available(row, now=None):
    """A past auction date is not a sale result; require recent exact-lot evidence."""
    if row.get('source') not in {'Allsop Commercial', 'Barnard Marcus'} or catalogue_status(row):
        return False
    if str(row.get('source_availability') or '').upper() not in {'AVAILABLE', 'UNSOLD', 'FOR SALE'}:
        return False
    try:
        checked = datetime.fromisoformat(str(row.get('availability_checked_at') or '').replace('Z', '+00:00'))
        if checked.tzinfo is None:
            return False
        age = ((now or datetime.now(timezone.utc)) - checked).total_seconds()
        return -300 <= age <= 14 * 3600
    except (KeyError, TypeError, ValueError):
        return False


def verified_undated_available(row, now=None):
    """Only exact, recently checked first-party status can substitute for a date."""
    source = row.get('source')
    status = str(row.get('source_availability') or '').strip().upper()
    allowed = {'iamsold': {'PRE-AUCTION MARKETING', 'LIVE NOW'},
               'Agents Property Auction': {'CURRENT'},
               'BidX1': {'AVAILABLE', 'FOR SALE', 'LIVE NOW', 'OPEN FOR BIDDING'}}
    if status not in allowed.get(source, set()):
        return False
    try:
        stamp = row.get('availability_checked_at')
        if source == 'Agents Property Auction':
            stamp = stamp or row.get('collected_at')
        checked = datetime.fromisoformat(str(stamp or '').replace('Z', '+00:00'))
        if checked.tzinfo is None:
            return False
        return -300 <= ((now or datetime.now(timezone.utc)) - checked).total_seconds() <= 14 * 3600
    except (TypeError, ValueError):
        return False


def auction_estates_date_matches(row):
    """Do not promote prior-catalogue lots using the generic next-sale heading."""
    if row.get('source') != 'Auction Estates':
        return True
    match = re.search(r'\bPart of the\s+(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(20\d{2})\s+auction\b', str(row.get('description') or ''), re.I)
    dates = []
    if match:
        try:
            dates.append(datetime.strptime(' '.join(match.groups()), '%d %B %Y').date().isoformat())
        except ValueError:
            return False
    raw = parse_qs(urlparse(str(row.get('legal_pack_url') or '')).query).get('auctiondate', [''])[0]
    if re.fullmatch(r'\d{8}', raw):
        try:
            dates.append(datetime.strptime(raw, '%Y%m%d').date().isoformat())
        except ValueError:
            return False
    return bool(dates) and all(day == row.get('auction_date') for day in dates)


def current_board_row(row, today=None):
    today = today or date.today()
    status = str(row.get('status') or '').strip().upper().replace('_', ' ')
    if catalogue_status(row) or status in {'ARCHIVED', 'AUCTION ENDED', 'COMPLETED', 'STALE SOURCE'}:
        return False
    if not auction_estates_date_matches(row):
        return False
    if verified_post_auction_available(row):
        return True
    try:
        return date.fromisoformat(str(row.get('auction_date') or row.get('date') or '')[:10]) >= today
    except ValueError:
        return verified_undated_available(row) if not (row.get('auction_date') or row.get('date')) else False


def available_row(row, today=None):
    return current_board_row(row, today) and not catalogue_status(row)
