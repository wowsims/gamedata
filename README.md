# gamedata

What changes in each WoW Classic Forever build and hotfix, read straight from the client data.

A scheduled workflow checks Blizzard's CDN and the latest hotfix cache every 30 minutes. When either
one moves, it exports every class spell, every item and the other tables forever reads (ExpectedStat,
talent trees, maps and more), diffs them against the last export, and opens
and merges a pull request. **Each merged pull request is one update**, and its description lists what
changed. Each patch and hotfix is also posted to Discord through the `DISCORD_WEBHOOK_URL` secret:
`scripts/discord_message.py` lists every spell and item change with its Wowhead link and the fields
that changed, then each changed table row (or, for a table that moved more than 8 rows, each changed
column with its row count). The repository variable `DISCORD_MARKS` can swap its 🟢 🔴 🟠 markers for three of the
server's own emoji, as `<:added:id>,<:removed:id>,<:changed:id>`.

## Layout

```
spells/<class>/
    <spec>.txt            the spec's talents and the spells of its skill line, one card per spell,
                          split by =======
    pets.txt              pet abilities (hunter, warlock)
    other.txt             the rest: set bonuses, item procs, NPC and leftover spells
items/items.txt           every item in the client, one card per item (collapsed in pull requests)
tables/<table>.txt        the other tables forever reads, one card per row (collapsed in pull requests)
patches/<version>/
    patch/                the first export on this build
    hotfix-<push>/        a later export with new hotfix pushes (hotfix-<lowest>+<n> for several)
    resync-<date>/        a forced re-export with no game change (the export tools changed)
        CHANGES.md        what was added, removed or changed, and from which build and hotfixes
        spells.diff       each changed spell as a diff of its card
        items.txt         the cards of the items this update added
        items-removed.txt the removed items' cards
        items-changed.diff each changed item as a diff of its card
        tables.diff       each added, removed or changed table row as a diff of its card
state.json                the build of the last export
hotfix-pushes.txt         every hotfix push the last export applied: `<push id> <entries>` per line
```

Git history on `spells/` shows the same changes over time, e.g. `git log -p -- spells/hunter/`.

A spell's file comes from forever's generated talent trees first, then the spec skill line that
teaches it, then a same-named spell of the class that is already placed (other ranks), then the
placed spell that triggers it. Anything none of those places is in `other.txt`.

## Where the data comes from

- **Build:** `wowf` as `us.version.battle.net` serves it, read off the CDN by
  [wowsims/forever](https://github.com/wowsims/forever)'s `tools/db2tool`.
- **Hotfixes:** raidbots' mirror of the client's `DBCache.bin`: the newest `forever` file for the
  CDN build or an older one, carried onto the CDN build with db2tool's `--carry-hotfixes`; the update's
  Hotfixes line names the build it was carried from. Only live `forever` files apply, so an item only
  the beta looked up stays out. With no such file the line says so and no hotfixes apply. Later pushes
  follow as `hotfix-<push>/`. Push ids are not in time order, so a run compares the whole push list
  with `hotfix-pushes.txt`, not the highest id. Records under push id 0 or below are the client's own lookup cache, not hotfixes, and are left out.
- **Spells:** `tools/spelldata -dump` from forever, after `gen_spelldata -everyClassSpell` has built the
  spell store from every spell whose class family is a player class. Each card shows the row's columns
  in words and as the client's own values. That store leaves out forever's own overrides, area bonuses
  and hand triggers, so a card states only what the game files state, and a change forever makes to one
  of them is not an update here. `scripts/split_spells.py` adds the tooltip, aura tooltip and
  description variables as the database stores them, `$` tokens unrendered.
- **Tables:** `scripts/export_tables.py` over the same database writes the tables in its `TABLES`
  list: the ones forever reads that no spell or item card shows, such as creature and player base values
  (`ExpectedStat`, `ExpectedStatMod`, `PlayerExpectedStat`), talent trees, item bonuses, armor tables,
  enchants, maps, difficulties and zones, and `ContentTuning` with `ContentTuningXExpected`, which say
  where an `ExpectedStatMod` applies. A card is the row's columns as the database stores them. A table
  new to the list is recorded as a baseline the first time, with nothing to compare. Spell rows no class
  or item card shows (creature spells) are in neither the cards nor these tables.
- **Items:** `scripts/export_items.py` over the same database. Stats come from the item's stat
  allocation and the `RandPropPoints` budget for its item level, quality and slot, and weapon damage
  comes from the `ItemDamage*` tables, as the client computes them. Base armor is not computed.
  A `casts` line gives the values of each spell the item casts, applies as an enchant (Shadow Oil) or
  triggers from there, so a hotfix to a consumable's or an item proc's spell shows on the item.

## Running it

The workflow runs on a schedule. To run it by hand, use **Actions → Update game data → Run workflow**.
`forever_ref` picks the forever commit to export with, and `force` records an export even when neither
the build nor the hotfixes moved.

To run it locally, with a forever checkout next to this one and its `tools/database/wowsims.db` built:

```sh
cd ../forever
go run ./tools/database/gen_spelldata -everyClassSpell -unchecked   # rewrites the store; git checkout it after
go run ./tools/spelldata -dump /tmp/dump
python3 ../gamedata/scripts/split_spells.py . tools/database/wowsims.db /tmp/dump /tmp/export/spells
python3 ../gamedata/scripts/export_items.py tools/database/wowsims.db /tmp/export/items/items.txt
python3 ../gamedata/scripts/export_tables.py tools/database/wowsims.db /tmp/export/tables
cd ../gamedata
python3 scripts/record_update.py --repo . --export /tmp/export --version <version> --build <build> \
    --product wowf --pushes <pushes.txt from scripts/dbcache_info.py> --hotfixes "<how>" --forever <sha>
```

## Discord

After each patch or hotfix merges, the workflow posts it to the Discord channel behind the
`DISCORD_WEBHOOK_URL` secret, written by `scripts/discord_message.py`. The repository variable
`DISCORD_MARKS` names the server's emoji for added, removed and changed, in that order
(`<:i_a:id>,<:i_d:id>,<:i_c:id>`); without it the post uses 🟢 🔴 🟠. The emoji images are in
`discord/` (`i_a.png`, `i_d.png`, `i_c.png`); a re-upload gives them new ids, so the variable then
needs the new codes, which Discord prints for `\:i_a:` sent in a channel.

To see a change to the message before it merges, post a recorded update to a test webhook:

```sh
scripts/discord_test.sh --dry-run                               # print the last update's messages
scripts/discord_test.sh patches/1.60.1.70707/hotfix-112709+97   # post that update
```

The script reads the webhook from `DISCORD_WEBHOOK_URL` or `~/.wowsims-discord-webhook`, and the
emoji from `DISCORD_MARKS` or `~/.wowsims-discord-marks`.
