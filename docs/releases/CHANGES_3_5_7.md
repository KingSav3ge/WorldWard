# WorldWard 3.5.7 Pre-Alpha: web app update

The web app in `Emergent/` takes Emergent's 1 December work from the `Emergent`
branch (merge of `498717d`):

- Email preferences, chapter emails for followed storybooks, gift previews and
  one-click (signed) unsubscribe links; speech to text.
- "What's new" notice and a release-notes archive for each engine edition.
- Engine updates trial-start on a copy of the real saves and roll back if any
  campaign fails to open; a managed Python 3.12 runs WorldWard's checks when the
  server's own Python is older.
- New admin password, read from the environment; tests read it the same way.

Before joining, the old engine copies (`codex_332/`, `branches/`) and the retired
password, which the save had brought back, were removed from the `Emergent` branch.
Game, Engine and Catalog are unchanged from 3.5.6.
