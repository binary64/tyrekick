"""Tyre Kicker core: records, check discovery, schema validation, release sources.

Everything here is Python stdlib only.

Versioning
----------
RECORD_SCHEMA   bumps when the *shape* of a record changes (new required field, renamed key).
ANALYSER_MAJOR  bumps when any check's output changes *meaning* (a field is computed
                differently, a verdict rule changes). Records with a different major are not
                comparable field-for-field; the release watcher re-tests an app when its latest
                release has no record for the current major.
The exact analyser build is the tyrekick git commit SHA recorded as `analyser_version`.
"""

RECORD_SCHEMA = 1
ANALYSER_MAJOR = 2      # 2: dynamic.dns_lookups holds only the app's lookups, not the runner's

# The sandbox the app runs in (.github/workflows/kick.yml, scripts/kick.sh). Records are
# only comparable within one environment; reanalysed records say "reanalysis".
ENVIRONMENT = "ubuntu-24.04-xvfb"
