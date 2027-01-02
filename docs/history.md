# History: what changed between versions

Everything here is generated from `results/<slug>/history.jsonl` ([record schema](record-schema.md))
by `scripts/views.py`, which the publish job runs after adding a record. It can be regenerated at
any time and never runs an app.

| Output | What |
| --- | --- |
| `results/<slug>/HISTORY.md` | changes per version, newest first; since when something is broken; charts |
| `results/<slug>/charts/*.svg` | download size, time to first window, peak memory, known vulnerabilities, network destinations. A chart needs two measured versions |
| `badges/<slug>/*.json` | [shields.io endpoint](https://shields.io/badges/endpoint-badge) badges for the newest version; the app page has the lines to copy |
| `results/<slug>/feed.xml`, `feed.xml` | Atom feeds of new records, per app and for all apps (newest 50) |

On the command line:

```bash
python3 scripts/diff.py xournalpp 1.3.7 1.3.8     # what changed (--all, --json)
python3 scripts/diff.py xournalpp --bisect        # since which version is something broken?
python3 scripts/views.py xournalpp                # rewrite the files above
```

## Reading a comparison

Versions are ordered by release date. Two things can change between two records: the app, and
Tyre Kicker itself. So each check is compared between the two most alike records there are:

1. both made by the same analyser commit;
2. different commits, but the same `ANALYSER_MAJOR` and check schema, which are comparable by
   [contract](record-schema.md#top-level-fields). The page says that the analysers differ;
3. anything else. If some version's file was tested by both analysers, a field that also changed
   there is listed under "Analyser changed", the rest under the app. If no file was, the change
   is listed as one that can't be told apart. Records from `scripts/reanalyse.py --append` count,
   and are the cheap way to get such a pair.

A check that didn't run, or failed, in either version is "not compared", never a change.

"Since when" only knows the versions that were tested: "missing since 1.3.0 (last good 1.2.10)"
means those two are neighbours in the history. Versions in between without a result are named.
One run per version can also be bad luck, so look at the run log before reporting a bug.

Small changes in noisy numbers (start-up time, memory) are left out; the limits are the `noise`
values below. They are guesses, not measurements.

## Adding fields for a check

A new check needs nothing: its data is compared anyway and shows up under "Other recorded
changes" by its field names. To give a field a label and a place in the main list, add a line to
[`data/history-fields.json`](https://github.com/binary64/tyrekick/blob/main/data/history-fields.json):

```json
{"path": "network.destinations[].host", "label": "Network destinations"}
```

`path` starts with the check's name (`record` for `verdict` and `size_bytes`). `a.b` goes into
objects, `*` matches every key (`{key}` in the label), `x[]` is the items of a list, `x[].y` that
key of every item, `x{}` the keys of an object. Lists are compared as sets.

| Key | Meaning |
| --- | --- |
| `good` | the values that count as working. Turns on "since when" for the field |
| `each_is_bad` | for lists: every item is a problem of its own (a missing library), named by this label with `{item}` |
| `bad_word` | the word used for bad, default "broken" |
| `skip` | values that mean "not measured" |
| `unit` | `bytes` or `ms` |
| `noise` | leave out changes up to this fraction |
| `versions` | `[name key, version key]` for lists of named, versioned things |
| `strip` | regex removed from each item |
| `min_major` | ignore records older than this `ANALYSER_MAJOR` |

`ignore` lists what is never compared (timestamps, log tails, things that depend on the day),
`normalise` rewrites random parts of names, and `trends` defines the charts.

## The website

<https://binary64.github.io/tyrekick/> is the `gh-pages` branch. `.github/workflows/pages.yml`
replaces it with one new commit after each push to `main` and after each finished test, backfill or
watch run: `scripts/build_site.py` copies the Markdown pages, images, badges and feeds, and GitHub's Jekyll
turns the Markdown into HTML. A separate branch rather than `main` `/docs`, so generated copies
stay out of `main`. It was switched on once with:

```bash
gh api -X POST repos/binary64/tyrekick/pages -f 'source[branch]=gh-pages' -f 'source[path]=/'
```

The feed addresses are `https://binary64.github.io/tyrekick/feed.xml` and
`https://binary64.github.io/tyrekick/results/<slug>/feed.xml`. The copy of `feed.xml` in the
repository is only updated on `main`, so open pull requests don't conflict over it.
