# WorldWard 3.5.9.1 Pre-Alpha: cooked meals, Arise writing, point releases

The first point release, a numbering option adopted by the user on 1 December 2026
(`docs/VERSION_POLICY.md`).
No change to play: the new engine rules are opt-in, and the new writing is
draft material the App cannot start yet.

## Engine

- **Cooked meals (`cook-split-1`, opt-in; the user's rule):** staple foods must
  be cooked at a hearth, using fuel and a cook. Grain, flour and pulses can be
  soaked as a basic dish at half value. Raw meat, fish and eggs give nothing
  uncooked. Bread, pies and cakes can be baked. Worlds without the profile eat
  as before.
- **Wages adopted:** under `labour-1`, a day's work earns 6 kg of barley's worth
  (8 kg at harvest), paid in the setting's money. Servants get their meals plus
  1.5 kg a day.

## Catalog

- **The Initiation (SS-06):** 26 passages with full routes for joining, refusing,
  leaving, withdrawing and putting off the invitation.
- **Midnight in Meridian (CC-06): Bellwether Steps,** a neighbourhood of 20 scenes,
  six recurring adults and five everyday places.
- **Pressure Falling (SS-17):** the original opening, preserved unchanged, and 17
  continuation passages.
- **SCP Foundation drafts:** the three campaign drafts with 31 continuation passages,
  under CC BY-SA 3.0 with credit to the SCP Wiki community
  (`catalog/design/campaign_drafts/scp_foundation_v1/ATTRIBUTION.md`).
- **Response depot v2:** 104 more stock responses, which must be loaded on purpose.
  Version 1 stays the default.

The drafts carried over from the old branches are copied unchanged into the
current layout.

## Versioning

A release may now add a fourth number (3.5.9 -> 3.5.9.1 -> 3.5.9.2) instead of
moving to the next edition (3.6.0).

## Known issues (directions sent to the Project chat)

- Over three years the village loses money: about 72,000 coins fall to 60,000.
  Middle-income households are drained, and poor households go short of food
  twice as often by year three.
- A harvest of 40% with no trader kills about three quarters of the village,
  and no almshouse exists.
- The living world is still not connected to Rise play.

## Checks

- Engine: 953 tests.
- App: unit suite and 168 interface checks.
- Catalog: verification passed.
- Four browser qualifiers, run from a fresh clone.
