# NESO 14-day wind forecast archive

A daily archive of NESO's "14 Days Ahead Operational Metered Wind Forecasts": the national
forecast and the wind-farm-level forecast, half-hourly, 0 to 14 days ahead.

NESO reissues both files about every hour and keeps no history on its data portal (checked 14 and
15 December 2026). This repository saves each day's files so that the forecasts can later be scored against
what happened.

- `archive.py` fetches the current files and saves each vintage once under `data/`, untouched and
  gzip-compressed. Standard library only.
- `.github/workflows/archive.yml` runs it every hour and commits anything new. It can also be run
  by hand from the Actions tab. Every national file is kept. The wind-farm file is large, so one
  is kept about every twelve hours.
- `data/manifest.jsonl` has one line per saved file: fetch time, row count and checksum.

A vintage is named by the portal's last-modified time, for example
`data/national/20261214T231734Z.csv.gz`.

This is the second, independent fetcher. The first runs on a laptop from the `gb-wind-bench`
project and writes the same layout, so the two can be merged by vintage. Archive started
14 December 2026 (laptop) and 15 December 2026 (here).

## Checking it

- The Actions tab shows a run every hour (GitHub may delay or skip some). GitHub emails the owner
  if a run fails.
- `wc -l data/manifest.jsonl` should grow by about 26 lines a day.
- A run that finds nothing new prints "nothing new" and commits nothing.

## Size

About 4.6 MB a day (two wind-farm files and 24 national files), so roughly 1.7 GB a year at
most, and less when runs are skipped. Review at about six months, before the repository passes 1 GB: the wind-farm files could move
to release assets or a bucket.

## See also

[geoffhancock/neso-wind-forecast-archive](https://github.com/geoffhancock/neso-wind-forecast-archive)
has archived the same dataset since 10 April 2026, about five or six times a day. It is the longer
record, and the better one for the wind-farm file. This archive keeps every hourly reissue of the
national file, from 15 December 2026.

## Licence and attribution

The data is published by NESO under the NESO Open Data Licence. Supported by National Energy SO
Open Data. This is my own archive, not affiliated with or endorsed by NESO. The
licence is at https://www.neso.energy/data-portal/ngeso-open-licence. The code in this repository was written with Claude Code.
