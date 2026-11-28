# abandon.__init__

from   datetime import datetime, timezone
from   typing   import Iterable, Iterator, List, Optional, Tuple

Item = Tuple[datetime, bytes]

class Tier:
    spec:   str  # e.g. '3m', the part of '10@3m' after the '@'
    limit:  int  # how many periods to keep an item from, e.g. 10
    length: int  # how many units make up one period, e.g. 3
    unit:   str  # 'h', 'd', 'm' or 'y'

    def __init__(self, spec: str, limit: int, length: int, unit: str) -> None:
        self.spec   = spec
        self.limit  = limit
        self.length = length
        self.unit   = unit

class TrackedTier(Tier):
    kept:        int
    last_period: Optional[int]

    def __init__(self, tier: Tier) -> None:
        Tier.__init__(self, tier.spec, tier.limit, tier.length, tier.unit)
        self.kept        = 0
        self.last_period = None

    def full(self) -> bool:
        return self.kept == self.limit

    def keep(self) -> None:
        assert(not self.full())
        self.kept += 1

class Decision:
    item_name: bytes
    item_time: datetime
    abandon:   bool
    tier:      Optional[Tier]

    def __init__(self, item_name: bytes, item_time: datetime) -> None:
        self.item_name = item_name
        self.item_time = item_time
        self.abandon   = True
        self.tier      = None

    def keep(self, tier: TrackedTier) -> None:
        assert(self.abandon)
        self.abandon = False
        self.tier    = tier
        tier.keep()

def period_key(unit: str, length: int, time: datetime) -> int:
    # Count whole units since the Unix epoch, so that periods of several units
    # start on calendar boundaries whenever 'length' divides the next unit up
    # (e.g. '6h' starts at midnight, '3m' at the start of a quarter).
    utc = time.astimezone(timezone.utc)
    if unit == 'y':
        return (utc.year - 1970) // length
    if unit == 'm':
        return ((utc.year - 1970) * 12 + utc.month - 1) // length
    if unit == 'd':
        return int(utc.timestamp() // 86400) // length
    if unit == 'h':
        return int(utc.timestamp() // 3600) // length
    raise RuntimeError('Unknown unit: ' + unit)

def abandon(tiers: List[Tier], items: Iterable[Item]) -> Iterator[Decision]:
    tracked = [TrackedTier(tier) for tier in tiers]

    previous_time: Optional[datetime] = None
    for item_time, item_name in items:
        if previous_time is not None:
            if item_time == previous_time:
                raise RuntimeError(f'Duplicate timestamp: {item_time}')
            if item_time > previous_time:
                raise RuntimeError(f'Items not newest first: {item_time} '
                                   f'after {previous_time}')
        previous_time = item_time

        decision = Decision(item_name, item_time)
        for tier in tracked:
            if tier.full():
                # This tier already keeps an item from each of its periods.
                continue

            item_period = period_key(tier.unit, tier.length, item_time)
            if item_period == tier.last_period:
                # A newer item already represents this period for this tier.
                continue
            tier.last_period = item_period

            if not decision.abandon:
                # An earlier tier already keeps this item, and that also
                # represents this period, so it doesn't use up one of this
                # tier's periods.
                continue

            # Don't stop here: later tiers still need to record this item's
            # period as seen, so that older items in it aren't kept for it.
            decision.keep(tier)

        yield decision
