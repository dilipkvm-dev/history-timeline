# Sample data

`prototype.json` holds the hand-made sample data from the clickable prototype (Dec 2026).
It's for testing the database, API and screens before real data is imported.

**Not for publication.** Borders are rough sketches, and events, rulers and dates were
written from general knowledge without checking against sources. Every record imported from
this file must carry `source` = "History Timeline prototype (hand-made sample data)" and
`licence` = "sample data, not for publication".

## What's in it

- `categories`: event categories with display colours (wars, leaders, inventions,
  architecture, literature).
- `polities`: 14 realms. Each has its years, summary, colour, key figures, border
  `snapshots` (a year, a label and a GeoJSON MultiPolygon in longitude/latitude), and
  `rulers`.
- `events`: 37 events, each with years, category, a place (name and coordinates), a summary
  and the realms involved (`polity_keys`). `one_liner` is empty for now.

## Things an import script needs to handle

- **Years** are signed integers: BCE is negative, and there is no year 0.
- **`end_year: null` on a polity** means it continues beyond 500 CE, the end of our window.
- **Rulers come in two shapes.** A single person has `name`, `title`, `from_year` and
  `to_year` (and sometimes a `note`). A row with `description` and `kind` instead describes
  a form of government or a group ("Republic: two consuls elected each year") and is not a
  person, so it must not go into the person table.
- **Places repeat** (Rome appears several times) and should become one place row each.
- **Key figures** have only a free-text `dates_note`, not exact years.
