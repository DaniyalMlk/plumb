# Roadmap

A tool for checking whether a company's reported figures agree with each
other, using the SEC's XBRL data. The phases build the comparison first and the
breadth afterwards, because a check that is wrong on one company is not
improved by running it on five hundred.

## Phase 1 — Facts that remember their filing

- [x] `Fact` and `Period`, with the accession number, form type and filing
      date kept on every fact and never collapsed
- [x] An instant and a duration ending on the same day are different periods
- [x] Parsers for the company-concept and company-facts endpoints
- [x] A malformed payload is refused rather than skipped, since a filing that
      cannot be read must not be reported as clean

## Phase 2 — Restatements

- [x] Grouping by concept, unit and period, and deliberately not by filing
- [x] A two-floor materiality rule, absolute and relative, each tested at its
      edge and each shown to mislead alone
- [x] Every revision measured from the original rather than from its neighbour
- [x] An amended filing told apart from an unannounced later revision
- [x] Checked against Apple's 2008 total assets: 39.6bn restated to 36.2bn

## Phase 3 — The balance identity

- [x] Assets against liabilities plus equity, compared inside one filing
- [x] A missing side is an absence of evidence and not a break
- [x] The tolerance set to absorb floating-point noise and nothing else: the
      first value chosen forgave $300 on a $300bn total, against a docstring
      claiming agreement to the dollar

## Phase 4 — A command and a client

- [x] `plumb restatements`, `balance` and `check`, from a CIK or a saved file
- [x] Exit status 0, 1 and 2 for clean, findings and error
- [x] An SEC client that requires a contact string and paces its requests
- [x] Every README figure recomputed by `examples/evidence.py`

## Phase 5 — A sweep, and a ranking

- [x] `plumb sweep` over a directory of saved payloads or a file of CIKs
- [x] A company that cannot be read is kept as its own outcome and counted,
      never dropped and never reported as clean
- [x] Only load failures are recoverable; a bug surfaces instead of being
      recorded as an unreadable company
- [x] Unannounced revisions ranked ahead of amended ones whatever their sizes,
      then by relative change, with a revision from zero sorting largest
- [x] Exit status 2 for a run with no findings and an unreadable company
- [x] The known-gaps line this closes had a predicate that still passed: it
      tested `check --cik A B`, and the feature arrived as a different command.
      Replaced by a predicate that goes through the command it describes

## Next

- [ ] A ticker-to-CIK lookup, so a sweep can be given symbols
- [ ] Segment revenues against the reported total, from the dimensional data
- [ ] IFRS concept names for the balance check
- [ ] Classifying a restatement by the note that accompanies it
