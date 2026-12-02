# Financial Ledger knowledge index

Open the brain directory as an Obsidian vault. Research notes enter through brain-ingest. For the visual second brain, open [the space map](second-brain.html) in any browser or [the canvas](second-brain.canvas) in Obsidian. Link each note to its source, related notes and reviewed SRS requirement IDs.

| Folder | Contents |
| --- | --- |
| inbox | Newly ingested notes awaiting refinement |
| projects | Ledger-specific decisions, stage reviews and AI-session records |
| areas | Ongoing engineering responsibilities |
| resources | Distilled reference material |
| archive | Inactive material retained for traceability |

[[log]] records vault operations. Add links to research notes as they are ingested.

| Work item | Research notes |
| --- | --- |
| [Requirements · #1](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/1) | [[http-outcomes]], [[bearer-ownership]], [[integer-money]], [[retry-identity]] |
| [Persistence · #2](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/2) | [[posting-transaction]], [[writer-contention]], [[snapshot-recovery]] |
| [Verification · #3](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/3) | [[verification-fixtures]], [[digest-continuity]], [[hosted-evidence]] |

[[knowledge-provenance]] describes the authorship convention.

## Waterfall phase records

The project follows the [waterfall plan](../docs/plan/waterfall-plan.md). Each phase has one record in projects.

| Phase | Course stage | Record |
| --- | --- | --- |
| 1 Requirements | Stage 1 | [[phase-1-requirements]] — drafting, checks and Stage 1 retrospective |
| 2 Design | Stage 2 | [[phase-2-design]] — design walkthrough and skill evaluation |
| 3 Implementation | Stage 3 build | [[phase-3-implementation]] — wallet and transfer checks |
| 4 Verification | Stage 3 submission | [[phase-4-verification]] — audit, recovery and workload evidence |
| 5 Release and review | Stage 4 | [[phase-5-release]] — rehearsal results |
| 6 Maintenance | Post-release | [[phase-6-maintenance]] — interface gap closure and defect fixes |

## Visual second brain

`python tools/brain_map.py` turns this vault, the ADRs, the skills and the SRS requirement IDs into two views. CI checks that both are up to date.

- [second-brain.html](second-brain.html): a starfield galaxy that works offline in any browser. The index is the core, phases are planets, research notes are stars, and requirements form the outer field. Click a star to read the note and follow its links. Add `#retry-identity` (any note ID) to the address to open that note.
- [second-brain.canvas](second-brain.canvas): the same map as an Obsidian canvas, with the notes as live cards.
- `.obsidian/snippets/second-brain-space.css`: puts a starfield behind Obsidian's graph and canvas, with glowing cards. The vault enables it in dark mode. Graph colours follow the PARA folders.
