# Roadmap

James, 1 Dec 2026: "do it all, except for the llm part". Everything below is in scope
except the vision-model screenshot verdict (no LLM anywhere in the pipeline).

| Stage | What | Depends on |
| --- | --- | --- |
| A | Versioned JSONL history, check plug-ins, raw evidence bundles, multi-version backfill, release watcher | - |
| B | Compatibility: distro matrix, FUSE, oldest-system map, Wayland, ARM, runtime dlopen misses | A |
| C | Security: signatures/checksums, SBOM + CVEs, ClamAV, VirusTotal hash lookup, persistence behaviour, Electron settings, setuid/polkit, hardening | A |
| D | Quality: desktop/icons/AppStream, update info, size breakdown, licences, debug clutter, packaging tool | A |
| E | Behaviour: startup time/memory/CPU, network by SNI, offline run, leftovers, accessibility, 2x screenshots | A |
| F1 | Per-app history: release diffs, regression bisect, trends, changelog, badges, RSS | A |
| G | Seed corpus: ~20 popular AppImages x last 5 releases | B, C, D, E |
| F2 | Ecosystem: aggregates, leaderboards, clusters, analyser regressions/flakiness/verdict churn, rule-based predictions, issue drafts (files only), Parquet/DuckDB dataset | F1, G |

Hard rules for every stage:
- The AppImage only ever runs in jobs with `permissions: contents: read`, no secrets, `persist-credentials: false`.
- Nothing is posted to other projects. Upstream issue text is written to files for a human to send.
- VirusTotal is hash lookup only, never an upload.
- No LLM or vision model in the pipeline.
