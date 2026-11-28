# Abandon

Modern filesystems (and backup systems) operate by allowing a user to take
snapshots of their datasets.  A common strategy is to have a cron job (or
similar) to take regular, frequent snapshots (e.g. hourly, or daily).  If left
unchecked, the list of snapshots will grow linearly with time.  For many modern
systems, these snapshots operate on a copy-on-write basis, adding insubstantial
overhead.

However, a large list of snapshots can add to administrative overhead: going
over a list of thousands of snapshots is not very convenient.  Typically, users
want to regularly prune the list of snapshots so that some specification of
snapshots (called *buckets*) remain.  e.g. 10 hourly snapshots, 30 daily
snapshots, 5 quarterly snapshots, 5 yearly snapshots.

`abandon` is a tool that takes the bucket specs as command line parameters, and
the list of snapshot creation time and snapshot name in reverse chronological
order on `stdin` will output the list of snapshot names that should be deleted
to satisfy the bucket specs.

Note that nothing in `abandon` is specific to any particular file nor backup
system, or even to such systems at all, but they are the motivating case for
this tool.

### Usage example

First, we generate a list of timestamps and item names corresponding to the
last 10 hours:

```bash
$ for i in $(seq 0 9); do echo $[ $(date +%s) - $i * 3600 ]	Item $i; done
1480276024	Item 0
1480272424	Item 1
1480268824	Item 2
1480265224	Item 3
1480261624	Item 4
1480258024	Item 5
1480254424	Item 6
1480250824	Item 7
1480247224	Item 8
1480243624	Item 9
```

Then, we ask `abandon` to preserve 5 hourly items, and see that it tells us to
delete the 5 oldest snapshots

```bash
$ for i in $(seq 0 9); do echo $[ $(date +%s) - $i * 3600 ]	Item $i; done \
        | python3 -m abandon 5@1h
Item 5
Item 6
Item 7
Item 8
Item 9
```

To make it easier to determine what remains, we can use the `comm` and `sort`
tools:

```bash
$ comm -23 \
         <(seq 0 9 | sed 's/^/Item '/ | sort) \
         <(for i in $(seq 0 9); do echo "$[ $(date +%s) - $i * 3600 ] Item $i"; done \
           | python3 -m abandon 5@1h | sort) \
         | sort -k2n
Item 0
Item 1
Item 2
Item 3
Item 4
```

We can try more complex scenarios.  e.g. 200 hourly items, but only keep 10
hourly and 10 daily snapshots.  This time the items count back from midnight
UTC on 2027-01-01, since which items are the newest of their day depends on the
time of day:

```bash
$ comm -23 \
         <(seq 0 199 | sed 's/^/Item '/ | sort) \
         <(for i in $(seq 0 199); do echo "$[ 1798761600 - $i * 3600 ] Item $i"; done \
           | python3 -m abandon 10@1h 10@1d | sort) \
         | sort -k2n
Item 0
Item 1
Item 2
Item 3
Item 4
Item 5
Item 6
Item 7
Item 8
Item 9
Item 25
Item 49
Item 73
Item 97
Item 121
Item 145
Item 169
Item 193
```

It kept the 10 most recent items, and then the newest item of each earlier day.
The newest items of the first two days (Item 0 on Jan 1st and Item 1 on Dec
31st) are already kept as hourly items, so they don't use up any of the 10 daily
buckets; the input only reaches back 8 more days, so 2 daily buckets are unused.

### Bucket specs

Bucket specs are expected to be of the form `<count>@<length><unit>`, e.g.
`5@1h` or `10@3m`.  Expected units are:

| unit | meaning |
| ---- | ------- |
| h    | hour    |
| d    | day     |
| m    | month   |
| y    | year    |

Each spec keeps the newest item from each of the `<count>` most recent periods
that contain an item, where a period is `<length>` units of the calendar in UTC.
Periods that contain no items don't count.  Periods of several units are
counted from the Unix epoch, so they start on calendar boundaries whenever
`<length>` divides the next unit up: `6h` periods start at midnight, `3m`
periods are calendar quarters and `10y` periods are decades.

Specs must be given from the shortest period to the longest.  A period whose
newest item is already kept by an earlier spec doesn't count towards a later
spec's `<count>`, so with `30@1d 20@1m` the 20 monthly items come from months
before the ones that the daily items cover.

Since periods are fixed to the calendar, the item kept for a period that has
ended never changes.  Running `abandon` after every new snapshot, and deleting
what it abandons each time, leaves the same snapshots as running it once over
every snapshot ever taken.

### Input format

Items are expected to be supplied newest first, as seconds since the Unix epoch
followed by whitespace followed by an item name.

`abandon` decides on each item as soon as it reads it, so it never holds the
whole list in memory.  It stops with an error at the first item that isn't
strictly older than the one before it, including one with a duplicate
timestamp.  Anything it has printed by then is safe to delete: a run over the
complete, correctly ordered list would abandon it too.

# License

Copyright (C) 2016 Masud Rahman

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies
of the Software, and to permit persons to whom the Software is furnished to do
so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

