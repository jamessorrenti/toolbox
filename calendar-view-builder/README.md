# Calendar View Builder

This tool has moved to its own repo: **[jamessorrenti/calendar-view-builder](https://github.com/jamessorrenti/calendar-view-builder)**.

The source (`Calendar_View_Builder.gs`, `Test.gs`, `README.md`, `CHANGELOG.md`) now lives there — that's where new development happens.

## Why `themes/` is still here

The `themes/` folder in this directory stays put on purpose. The script's `Import Theme` feature fetches theme JSON from
`raw.githubusercontent.com/jamessorrenti/toolbox/main/calendar-view-builder/themes/...`, and every already-installed copy of
the script (across whatever spreadsheets people copied it into) has that URL baked in. Moving or deleting these files would
break Import Theme for those existing installs with no way to push a fix to them.

New themes get added/edited here, in this folder, so the fetch URL keeps resolving. The [public
repo](https://github.com/jamessorrenti/calendar-view-builder/tree/main/themes) carries its own copy of `themes/` too (for
anyone browsing or forking there) — keep the two in sync by hand when a theme changes.
