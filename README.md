# plumb

Check whether a company's reported numbers agree with each other.

A plumb line tests whether something is true. This tests whether a filing is:
whether the balance sheet balances inside each filing, and whether a figure a
company reported once has since become a different figure.

```bash
pip install plumb-filings
export PLUMB_USER_AGENT="plumb (you@example.com)"   # the SEC requires a contact
plumb check --cik 320193
```

## What it finds

Apple's total assets at 27 September 2008, as the SEC's own data records them:

| filed | form | total assets |
|---|---|---|
| 2009-07-22 | 10-Q | $39,572,000,000 |
| 2009-10-27 | 10-K | $39,572,000,000 |
| 2010-01-25 | 10-K/A | $36,171,000,000 |

One balance-sheet date, two totals. `plumb` reads that as:

```
1 material restatement(s):

  Assets — period 2008-09-27 [USD]
    39.6bn (10-Q, filed 2009-07-22)  ->  36.2bn (10-K/A, filed 2010-01-25)
    change -3.4bn (-8.6%, down) — amended filing
```

A change of -3,401,000,000 dollars, from 3 reported instances of the same
figure. Nothing here is inferred from prose: the SEC's XBRL API keeps every
reported instance of every fact, tagged with the filing it came from, so a
restatement is two entries for the same concept and period carrying different
values.

## What is checked, and against what

| claim | checked against | result |
|---|---|---|
| Apple's 2008 total assets were restated | the three entries the SEC serves, saved verbatim | 39.6bn to 36.2bn, -8.6% |
| The restatement arrived by amendment | the form type on the revising filing | amended filing (10-K/A) |
| Two filings that agree are not flagged | the 10-Q and 10-K of the same fixture | no finding |

```bash
python examples/evidence.py     # every figure above, non-zero if one moves
```

Behind them: 110 tests on Python 3.10 through 3.13.

## The two checks

**Restatements.** Facts are grouped by concept, unit and period, and never by
filing, because facts from different filings about the same period are exactly
what needs comparing. A disagreement is reported when it clears two floors at
once: an absolute one (default 1,000,000 in the fact's own unit) and a relative
one (default 0.5% of the original). Either alone misleads. A relative floor
flags a $40 move on a $1,000 balance; an absolute floor flags a $2m move on a
$900bn balance sheet.

Each revision is measured from the figure as first reported, not from its
neighbour. A figure that went 100 to 50 to 100 is one departure and a return,
and chaining the comparisons would report it as two large moves.

A revision that arrives in an amended filing is told apart from one that
appears in an ordinary later filing. The second is the more interesting case,
because nothing announces it.

**Balance.** Assets must equal liabilities plus equity. The comparison is made
inside one filing. Taking assets from the latest filing and the other side from
an earlier one compares across a restatement, and reports a break that no
filing ever contained.

## Use

```bash
plumb restatements --cik 320193              # live from the SEC
plumb balance --file saved_companyfacts.json # or from a saved payload
plumb check --cik 320193 --json              # both, machine-readable
plumb restatements --cik 320193 --min-absolute 1e9 --min-relative 0.05
```

Exit status is 0 when clean, 1 when there are findings and 2 on an error.

### Across many companies

```bash
plumb sweep --ciks ciks.txt        # one CIK per line, fetched from the SEC
plumb sweep --dir saved_payloads/  # or a directory of saved JSON
```

```
4 companies: 1 clean, 2 with findings, 1 unreadable

2 restatement(s), unannounced first:

  UNANNOUNCED   -20.0%      800m -> 640m      Revenues 2019-01-01..2019-12-31  Synthetic Quiet Co (synthetic_quiet)
  amended        -8.6%    39.6bn -> 36.2bn    Assets 2008-09-27  Apple Inc. (apple)
```

That output is from `tests/fixtures/sweep`, where the Apple entry is real and
the two `Synthetic` companies are made up to exercise the ordering.

A revision nothing announced ranks ahead of an amended one, whatever their
sizes, and a company that could not be read is listed and counted on its own
rather than dropped: leaving it out would shrink the denominator and flatter
the clean share. A sweep with no findings and one unreadable company exits 2,
because nothing was established as clean.

```python
from plumb import SecClient, facts_from_company_facts, find_restatements

client = SecClient("plumb (you@example.com)")
facts = facts_from_company_facts(client.company_facts(320193))
for r in find_restatements(facts):
    print(r.concept, r.period, r.change, r.by_amendment)
```

## Known gaps

- **Segments are not checked.** Segment revenues summing to the reported total
  is the obvious next check, and segment data is dimensional: it is not in the
  company-facts endpoint this reads.
- **A restatement is not explained.** An accounting-standard adoption, an
  error correction and a reclassification all look the same here. Apple's
  above was the retrospective adoption of new revenue rules, which is benign.
  A finding is a reason to read the filing, not a conclusion about it.
- **Only US GAAP concept names.** The balance check looks for `Assets` and
  `LiabilitiesAndStockholdersEquity`; IFRS filers tag differently.
- **A sweep takes CIKs, not tickers.** The list has to be central index keys;
  nothing here maps `AAPL` to `320193`.

## Licence

MIT
