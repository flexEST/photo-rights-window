# Photo Rights Window

Check whether the permissions recorded by a publishing team cover a planned photo placement. Instead of a single yes/no per asset, the audit shows the exact uncovered date ranges for each channel and territory, along with the evidence recorded for covered ranges.

## Run it

Python 3.10+; no dependencies or network calls.

```sh
python3 audit.py example/campaign.json
python3 -m unittest -v
```

The synthetic launch has one uncovered web day on December 9, between two permission windows. Print coverage is not documented for any of its eight days because its permission record has no evidence reference. The example intentionally exits 1.

## Prepare a snapshot

- `as_of`: the date on which to evaluate available records, not the publication date.
- `uses`: unique `id`, `asset` and `asset_revision` identifiers; inclusive `start` and `end`; nonempty `channels` and `territories` arrays. Each channel × territory combination is checked independently.
- `permissions`: stable `id`, positive integer `revision`, `recorded` date, and `status` of `active` or `withdrawn`. Also supply the same asset, window, channel and territory fields as a use, and an `evidence` reference (or omit it/leave it null if unavailable). Each revision is a full replacement for that permission ID. Only the latest revision recorded by `as_of` is considered; equal recorded dates use revision number. Keep evidence references opaque and files private. The script doesn't open evidence references.

Dates must be `YYYY-MM-DD` and represent whole civil days. Identifiers match exactly. Use one stable territory per code; no implicit hierarchy, world wildcard, timezone conversion, or assumed permission for edits.

Different valid documents can cover adjacent windows. A withdrawn or undocumented permission does not nullify an independent documented permission. Review conflicts manually if they matter in your records. The report shows which records intersect each interval even when they don't qualify as evidence. Exit 0 = no coverage gaps in this snapshot; 1 = gaps to review; 2 = invalid input or file error.

This is a planning aid, **not legal advice or clearance**. It neither interprets licenses nor checks evidence authenticity, attribution, legal authority, or restrictions other than the fields given. Consult your actual documents before publishing.
