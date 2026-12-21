# 2. 2.0 becomes main, 1.20.x takes the fixes for 1.x

- Status: Accepted
- Date: 2026-12-21

## Context

django-lfs 2.0 stores and calculates money as `Decimal` instead of float. Its migrations change the amount columns
of products, carts, orders, shipping, payment, vouchers, discounts, criteria and taxes, and they stop on values that
do not fit the new fields. Price calculators and add-ons that return or expect floats keep working with a
`DeprecationWarning`, but each shop and each add-on has to be checked and upgraded on its own schedule.

Until now, 2.0 lived on the branch `2.0`, and `main` was the 1.x line. Every change to `main` had to be merged into
`2.0` by hand, and 2.0 could not be released from `main`.

The shops that run LFS (the Höhne shops and other known users) cannot all move to 2.0 on the day it is released, and
they may need a fix on 1.x in the meantime.

## Decision

- With the release of 2.0.0, the branch `2.0` is merged into `main`. From then on `main` is the 2.x line, and new
  features and fixes go to `main` as before.
- Fixes for 1.x go to the branch `1.20.x`, made from the tag `version/1.20.1`, and are released from there as
  1.20.y (tag `version/1.20.y`).
- 1.x gets fixes only, no features, and only for a limited time: until the Höhne shops and the known users run 2.x.
  When that is the case, `1.20.x` is no longer maintained.

## Alternatives considered

- **Keep `2.0` as a long-lived branch next to `main`.** Releases of 2.x would come from a branch other than `main`,
  and every change would still have to be merged between the two lines in the direction of the newer one. The newer
  line would stay the side branch although it is where the work happens.
- **No maintenance of 1.x.** Simplest, but a shop that cannot upgrade yet would have no way to get a security or bug
  fix without taking the money migration at the same time.

## Consequences

- CI runs on pushes to `1.20.x` as well as to `main` (`.github/workflows/ci.yml`), and on pull requests against
  either.
- A fix that concerns both lines is made on `1.20.x` (or `main`) and carried over to the other line by hand, with
  its own pull request; nothing is merged between the lines automatically.
- The add-ons that work with both lines pin django-lfs below 3 (`<3`); an add-on that needs 2.x raises its lower
  bound to 2.0.
- Each 1.20.y release needs its own HISTORY entry and upgrade notes on `1.20.x`; they are carried over to `main` so
  that the release notes of 2.x list them too.

## Links

- Upgrade notes: `docs/introduction/upgrade_notes.rst`, "Upgrading from 1.20 to 2.0"
- Money as `Decimal`: `docs/developer/money.rst`, `src/lfs/core/money.py`
- CI: `.github/workflows/ci.yml`
