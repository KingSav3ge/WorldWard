# WorldWard 3.5.9.2 Pre-Alpha: a village economy that lasts years

There's no change to play: the new rules are opt-in (`rules.economy = "trade-1"`).

## Engine

- **Three-year money checks.** `tools/stress_people.py --years 3` reports, for
  each year:
  - coin held by each wealth class, the treasury and the steward's store;
  - what the trader paid the village and what the village paid the trader;
  - how often each class went short of food.
- **Where the money went.** The village did earn from outside: the trader buys
  about 50,000 farthings of timber, wattle and thatch a year. But households
  short of food bought the food that spoils fastest first, which at the trader
  was cheese: about 9 tonnes a year, at six times barley's price for the same
  energy. Coin from people who died without heirs also sat unused in the
  steward's store.
- **Trade rules `trade-1`** (both parts adopted by the user on 2 December 2026):
  - **Thrifty buying:** a household short of food buys the most energy for its
    money first.
  - **Heirless coin to the treasury:** coin left by people with no heirs goes to
    the treasury, which spends it on wages and repairs.
  - Two optional trader rules exist but are off.
- **The steady-state target** (adopted by the user on 2 December 2026). Over a
  3-year run on an ordinary harvest, total coin may grow but never falls by more
  than 10% in any year. Poor households must be short of food on fewer than 12%
  of days in every year. With `trade-1`, an 80-household village meets it:
  - coin rises from 49,580 to 173,359;
  - poor households are short on 5.4%, 7.5% and 6.9% of days.
- **Clear decision counts.** Every recorded decision now names its kind, so
  reports no longer count decisions under words like "the" or "was".

## Still open

- **Coin piles up.** Coin now grows to about 3.5 times its starting amount in
  three years, because timber sales far exceed what the village spends.
  Comfortable households still lose coin (29,352 to 14,800); they pay the wages.
- **Home plots and settlement farms (`plots-1`)** are not in this release. That
  work is due to be redone around the region stages, following the user's rule
  that home plots depend on circumstances.

## Checks

- Engine: 965 tests.
- App: unit suite and 168 interface checks.
- Catalog: verification passed.
- Four browser qualifiers, run from a fresh clone.
