# Concord field guide

Run `<group> --help` on the CLI or use `/routes` to enumerate commands. Each mutation takes one JSON object and returns an object. For commands reading from stdin terminate input after the object. Labels, clips, locales, export names and requests are short identifiers. Inspect operations keep identifiers and deterministic ordering for reproducible diffs.

- `dictionary register` accepts `dictionary`, `bridge`, `language`, and `labels`. A label has `code`, `family`, and `meaning`. The bridge identifies the family namespace shared by several frozen dictionaries.
- `board freeze` accepts `board`, `dictionary`, `roles`, and `clips`. There are two distinct roles. A clip has `clip`, `locator`, `length_ms`, and `locale`.
- `forms submit` needs a `board` and `judgments`. Each judgment has `clip`, `role`, `label`, `dictionary`, `revision` and `by`, which is the reviewer identifier. Revisions are positive integers. Report population starts at the roster, including clips with no judgments.
- `report summary` takes a `board` and optional `locale`. `report pairs` and `report transitions` can inspect underlying support. Undefined statistics are JSON `null`.
- `export create` takes a `board` and an `export`. `export info` uses `export`. A leaf CSV contains frozen clip, locator, locale, duration and label values.
- `client update` accepts `client`, `version`, `schema`, `dictionary` and `boards`. Supported schema names are `leaf` and `family`, and `dictionary` names the leaf dictionary or family bridge respectively. Later updates carry `expected` with the previous profile version.
- `pickup collect` takes `client`, `request`, `export`. The retry key is scoped to the client. `pickup download` and `pickup revoke` take `client` and `ticket`. `pickup history` takes a `client`.

`samples/full.json` contains two exact pairs plus two roster clips without judgments. `samples/mixed.json` preserves the same codes and clip/role counts but changes the source dictionary of the west receipt for clip `b`. Use a fresh database to compare these two files.
