#!/usr/bin/env python3
"""Writes the tables of forever's client database (tools/database/wowsims.db) that forever reads and no
spell or item card shows, one file per table, one card per row sorted by id, split by a line of =======.

These are creature and player base values (ExpectedStat, ExpectedStatMod and the content they apply to,
PlayerExpectedStat), talent trees, item bonuses, armor tables, enchants, maps, difficulties and zones.
A hotfix to one of them moves no card in spells/ or items/, so without these files it would read as
"nothing changed". A table in TABLES the database does not hold is skipped.

A card is the row's id and name, then each column and its value, as the database stores it. Float
columns are float32 in the game files and print with the fewest digits that read back as the same
float32, so 60.4529151916504 prints as 60.45291.

    export_tables.py <wowsims.db> <out dir>
"""
import os
import sqlite3
import struct
import sys

SEPARATOR = "=======\n"

# The tables forever extracts and reads (sim/ or tools/) that no spell or item card shows, and
# ContentTuning with ContentTuningXExpected, which say where an ExpectedStatMod applies.
TABLES = [
    "AreaGroupMember", "AreaTable", "ArmorLocation", "ContentTuning", "ContentTuningXExpected", "CurvePoint",
    "Difficulty", "DungeonEncounter", "ExpectedStat", "ExpectedStatMod", "Faction", "ItemArmorQuality",
    "ItemArmorShield", "ItemArmorTotal", "ItemBonus", "ItemBonusTreeNode", "ItemDamageAmmo", "ItemSetSpell",
    "ItemXBonusTree", "JournalEncounter", "JournalEncounterItem", "Map", "MapDifficulty", "PlayerExpectedStat",
    "SpellCategory", "SpellItemEnchantment", "SpellMechanic", "SpellScaling", "SpellShapeshiftForm", "Talent",
    "TalentTab", "TraitDefinition", "TraitDefinitionEffectPoints", "TraitEdge", "TraitNode", "TraitNodeEntry",
    "TraitNodeXTraitNodeEntry",
]


def float32(v):
    """The shortest text that reads back as the same float32."""
    target = struct.pack("f", v)
    for digits in range(6, 10):
        text = format(v, f".{digits}g")
        if struct.pack("f", float(text)) == target:
            return text
    return repr(v)


def value(v):
    if isinstance(v, float):
        try:
            return float32(v)
        except OverflowError:
            return repr(v)
    return str(v).replace("\r", "").replace("\n", "\\n")


def tuning_maps(db):
    """The names of the maps each content tuning applies to, by ContentTuningID."""
    maps = {}
    try:
        rows = db.execute("SELECT DISTINCT d.ContentTuningID, m.MapName_lang FROM MapDifficulty d JOIN Map m ON m.ID = d.MapID "
                          "WHERE d.ContentTuningID != 0 ORDER BY m.MapName_lang")
        for tuning, name in rows:
            maps.setdefault(tuning, []).append(name)
    except sqlite3.OperationalError:
        pass
    return {tuning: " / ".join(names) for tuning, names in maps.items()}


# A content tuning row names no content of its own, so its card is named after the maps it applies to.
TUNING_COLUMN = {"ContentTuning": "ID", "ContentTuningXExpected": "ContentTuningID"}


def export(db, table, path):
    # table_info leaves out the generated columns an array column spreads into (Flags_0, Flags_1).
    columns = [row[1] for row in db.execute(f'PRAGMA table_info("{table}")')]
    if "ID" not in columns:
        return 0
    names = [c for c in columns if c.endswith("_lang")]
    width = max(len(c) for c in columns) + 2
    cards = []
    maps = tuning_maps(db) if table in TUNING_COLUMN else {}
    for row in db.execute(f'SELECT {", ".join(f"[{c}]" for c in columns)} FROM "{table}" ORDER BY ID'):
        fields = dict(zip(columns, row))
        label = next((fields[c] for c in names if fields[c]), None)
        if label is None and table in TUNING_COLUMN:
            label = maps.get(fields[TUNING_COLUMN[table]])
        label = label or f"{table} {fields['ID']}"
        lines = [f"{fields['ID']} {value(label)}"]
        lines += [f"{c.ljust(width)}{value(fields[c])}" for c in columns if c != "ID" and c not in names]
        lines += [f"{c.ljust(width)}{value(fields[c])}" for c in names if fields[c]]
        cards.append("\n".join(lines) + "\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write(SEPARATOR.join(cards))
    return len(cards)


def main():
    db_path, out_dir = sys.argv[1:3]
    db = sqlite3.connect(db_path)
    os.makedirs(out_dir, exist_ok=True)
    held = {t for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    for table in TABLES:
        if table in held:
            rows = export(db, table, os.path.join(out_dir, f"{table}.txt"))
            print(f"{table}: {rows} rows", file=sys.stderr)


if __name__ == "__main__":
    main()
