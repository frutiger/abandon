# abandon.__main__

import argparse
import re
import sys
from   datetime import datetime, timezone
from   typing   import BinaryIO, Iterator, List, Tuple

from abandon import abandon, Item, Tier

# Rough lengths, only used to check that tiers go from shortest to longest.
UNIT_SECONDS = {
    'h': 3600,
    'd': 86400,
    'm': 2629746,
    'y': 31556952,
}

def split_item(line: bytes) -> Item:
    fields = line.split(maxsplit=1)
    if len(fields) != 2:
        raise RuntimeError(f'Expected a timestamp and a name: {line!r}')
    timestamp_str, data = fields
    timestamp = datetime.fromtimestamp(float(timestamp_str), tz=timezone.utc)
    if not data.endswith(b'\n'):
        data += b'\n'
    return timestamp, data

def parse_items(infile: BinaryIO) -> Iterator[Item]:
    for line in infile:
        yield split_item(line)

def parse_tier(tier_spec: str) -> Tier:
    match = re.fullmatch(r'(\d+)@((\d+)([hdmy]))', tier_spec)
    if match is None:
        raise RuntimeError(f'Bucket spec ({tier_spec}) must look like 30@1d')
    limit  = int(match.group(1))
    length = int(match.group(3))
    if limit == 0 or length == 0:
        raise RuntimeError(f'Bucket spec ({tier_spec}) must use positive '
                           'numbers')
    return Tier(match.group(2), limit, length, match.group(4))

def parse_tiers(tier_specs: List[str]) -> List[Tier]:
    tiers = [parse_tier(spec) for spec in tier_specs]
    for shorter, longer in zip(tiers, tiers[1:]):
        if (longer.length  * UNIT_SECONDS[longer.unit] <
            shorter.length * UNIT_SECONDS[shorter.unit]):
            raise RuntimeError(f'Bucket specs must go from shortest to longest '
                               f'period: {shorter.spec} before {longer.spec}')
    return tiers

def parse_args() -> Tuple[bool, List[Tier]]:
    parser = argparse.ArgumentParser()
    parser.add_argument('-v', '--verbose', action='store_true')
    parser.add_argument('buckets', nargs='*')
    args = parser.parse_args()
    return args.verbose, parse_tiers(args.buckets)

def main() -> None:
    verbose, tiers = parse_args()
    items          = parse_items(sys.stdin.buffer)

    for decision in abandon(tiers, items):
        if not verbose:
            if decision.abandon:
                sys.stdout.buffer.write(decision.item_name)
        else:
            if not decision.abandon:
                assert(decision.tier is not None)
                sys.stdout.buffer.write(decision.tier.spec.encode('ascii'))
            else:
                sys.stdout.buffer.write(b' ')
            sys.stdout.buffer.write(b'\t')
            sys.stdout.buffer.write(str(decision.item_time).encode('ascii'))
            sys.stdout.buffer.write(b'\t')
            sys.stdout.buffer.write(decision.item_name)

if __name__ == '__main__':
    main()
