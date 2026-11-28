# tests.abandon

import random
from datetime import datetime, timedelta, timezone
from typing   import List
from unittest import TestCase

from abandon          import abandon, Decision, Item, period_key
from abandon.__main__ import parse_tiers, split_item

def at(year: int, month: int, day: int, hour: int = 0) -> datetime:
    return datetime(year, month, day, hour, tzinfo=timezone.utc)

def hours(newest: datetime, count: int) -> List[datetime]:
    return [newest - timedelta(hours=i) for i in range(count)]

def days(newest: datetime, count: int) -> List[datetime]:
    return [newest - timedelta(days=i) for i in range(count)]

def items(times: List[datetime]) -> List[Item]:
    return [(time, time.isoformat().encode('ascii'))
            for time in sorted(times, reverse=True)]

def decide(specs: List[str], times: List[datetime]) -> List[Decision]:
    return list(abandon(parse_tiers(specs), items(times)))

def kept(specs: List[str], times: List[datetime]) -> List[datetime]:
    return [d.item_time for d in decide(specs, times) if not d.abandon]

class AllItemsAbandonedWhenNoBuckets(TestCase):
    def test(self) -> None:
        decisions = decide([], days(at(2026, 11, 22), 5))
        self.assertEqual(len(decisions), 5)
        self.assertTrue(all(d.abandon for d in decisions))

class NoItemsNoDecisions(TestCase):
    def test(self) -> None:
        self.assertEqual(decide(['30@1d'], []), [])

class SingleItemKept(TestCase):
    def test(self) -> None:
        self.assertEqual(kept(['5@1h'], [at(2026, 11, 22)]),
                         [at(2026, 11, 22)])

class OneDecisionPerItemInInputOrder(TestCase):
    def test(self) -> None:
        times     = hours(at(2026, 11, 22, 12), 100)
        decisions = decide(['10@1h', '3@1d', '2@1m'], times)
        self.assertEqual([d.item_time for d in decisions], times)

class NewestItemInEachPeriodKept(TestCase):
    def test(self) -> None:
        times = [at(2026, 11, 22, 20), at(2026, 11, 22, 10),
                 at(2026, 11, 21, 23), at(2026, 11, 21,  1),
                 at(2026, 11, 20,  5)]
        self.assertEqual(kept(['3@1d'], times),
                         [at(2026, 11, 22, 20),
                          at(2026, 11, 21, 23),
                          at(2026, 11, 20,  5)])

class KeepsExactlyLimitPeriods(TestCase):
    def test(self) -> None:
        self.assertEqual(kept(['30@1d'], days(at(2026, 11, 22), 40)),
                         days(at(2026, 11, 22), 30))

class EmptyPeriodsDontCount(TestCase):
    def test(self) -> None:
        times = [at(2026, 11, 22), at(2026, 11, 20),
                 at(2026, 11, 13), at(2026, 10, 31)]
        self.assertEqual(kept(['3@1d'], times),
                         [at(2026, 11, 22), at(2026, 11, 20), at(2026, 11, 13)])

class MonthsAreCalendarMonths(TestCase):
    def test(self) -> None:
        # Mar 1 and Mar 31 are 30 days apart but in the same month; Jan 31 and
        # Mar 1 are 29 days apart but in different months.
        times = [at(2027, 3, 31), at(2027, 3, 1), at(2027, 1, 31)]
        self.assertEqual(kept(['2@1m'], times),
                         [at(2027, 3, 31), at(2027, 1, 31)])

class PeriodsStartOnCalendarBoundaries(TestCase):
    def test(self) -> None:
        self.assertEqual(period_key('d', 1, at(2026, 11, 22, 21)), 20779)
        self.assertEqual(period_key('d', 1, at(1969, 12, 31, 23)), -1)

        quarter = period_key('m', 3, at(2026, 10, 1))
        self.assertEqual(period_key('m', 3, at(2026, 12, 31, 23)), quarter)
        self.assertNotEqual(period_key('m', 3, at(2026, 9, 30, 23)), quarter)

        six_hours = period_key('h', 6, at(2026, 11, 22, 0))
        self.assertEqual(period_key('h', 6, at(2026, 11, 22, 5)), six_hours)
        self.assertNotEqual(period_key('h', 6, at(2026, 11, 22, 6)), six_hours)
        self.assertNotEqual(period_key('h', 6, at(2026, 11, 21, 23)),
                            six_hours)

        decade = period_key('y', 10, at(2020, 1, 1))
        self.assertEqual(period_key('y', 10, at(2029, 12, 31)), decade)
        self.assertNotEqual(period_key('y', 10, at(2019, 12, 31)), decade)

class LaterTiersSkipPeriodsAlreadyKept(TestCase):
    def test(self) -> None:
        # The dailies run from Nov 22 back to Oct 24, and so include the newest
        # items of November and October; the monthlies are September's and
        # August's.
        decisions = decide(['30@1d', '2@1m'], days(at(2026, 11, 22), 90))
        labels    = {d.item_time: d.tier.spec
                     for d in decisions if d.tier is not None}
        expected  = {time: '1d' for time in days(at(2026, 11, 22), 30)}
        expected[at(2026, 9, 30)] = '1m'
        expected[at(2026, 8, 31)] = '1m'
        self.assertEqual(labels, expected)

class RejectsItemsNotNewestFirst(TestCase):
    def test(self) -> None:
        tiers = parse_tiers(['1@1d'])
        with self.assertRaises(RuntimeError):
            list(abandon(tiers, [(at(2026, 11, 21), b'a\n'),
                                 (at(2026, 11, 22), b'b\n')]))
        with self.assertRaises(RuntimeError):
            list(abandon(tiers, [(at(2026, 11, 22), b'a\n'),
                                 (at(2026, 11, 22), b'b\n')]))

class RejectsBadBucketSpecs(TestCase):
    def test(self) -> None:
        for specs in [['5@h'], ['0@1d'], ['5@0d'], ['5'], ['5@1w'],
                      ['10@1y', '30@1d']]:
            with self.assertRaises(RuntimeError, msg=specs):
                parse_tiers(specs)

class SplitsItemLines(TestCase):
    def test(self) -> None:
        self.assertEqual(split_item(b'1795305600\tbackup/repos@20261122\n'),
                         (at(2026, 11, 22), b'backup/repos@20261122\n'))
        self.assertEqual(split_item(b'1795305600 no newline'),
                         (at(2026, 11, 22), b'no newline\n'))
        for line in [b'\n', b'1795305600\n']:
            with self.assertRaises(RuntimeError, msg=line):
                split_item(line)

def random_times(rng: random.Random, count: int) -> List[datetime]:
    offsets = rng.sample(range(3 * 365 * 24), count)
    return [at(2024, 1, 1) + timedelta(hours=offset) for offset in offsets]

class SubsetsOnlyAbandonWhatTheFullSetWould(TestCase):
    # 'abandon' can fail part way through its input (e.g. on a line that is out
    # of order), after it has already written some of its output.  What it read
    # before failing may be missing snapshots that belong between the ones it
    # saw, so anything it abandons from a subset of the snapshots must also be
    # abandoned by a run over all of them.
    def test(self) -> None:
        rng   = random.Random(0)
        specs = ['24@1h', '10@5h', '30@1d', '8@7d', '12@1m', '5@1y']
        for _ in range(10):
            times    = random_times(rng, 200)
            expected = set(times) - set(kept(specs, times))
            for _ in range(50):
                subset    = rng.sample(times, rng.randrange(len(times) + 1))
                abandoned = set(subset) - set(kept(specs, subset))
                self.assertLessEqual(abandoned, expected)

class RepeatedRunsMatchOneRunOverEverything(TestCase):
    # Prune after every day's snapshots, as a backup job would; at any point,
    # what remains should be what a single run over every snapshot ever taken
    # keeps.
    def test(self) -> None:
        rng      = random.Random(0)
        specs    = ['30@1d', '20@1m', '10@1y']
        taken:     List[datetime] = []
        remaining: List[datetime] = []
        for day in range(3 * 365):
            for hour in sorted(rng.sample(range(24), rng.randrange(4))):
                time = at(2024, 1, 1) + timedelta(days=day, hours=hour)
                taken.append(time)
                remaining.append(time)
            remaining = kept(specs, remaining)
            if day % 30 == 0:
                self.assertEqual(remaining, kept(specs, taken))

        self.assertEqual(remaining, kept(specs, taken))
        # The monthlies keep 20 months beyond the one or more that the dailies
        # cover.
        months = {(time.year, time.month) for time in remaining}
        self.assertGreaterEqual(len(months), 21)
