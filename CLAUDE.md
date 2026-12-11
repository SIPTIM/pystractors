# pystractors: rules for Claude Code sessions and agents

<!-- BEGIN SIPTIM PROVENANCE RULE (synced from SIPTIM/DataManual/PROVENANCE.md; edit there) -->
## Data provenance (MANDATORY, PI rule of 2026-12-11)

Applies to every session or agent that turns scans, images or PDFs into data
(transcription, OCR, parsing, model-vision reads). A deliverable that does not meet
all four points is not done.

1. **No inline code for data-producing steps.** Every crop, render, OCR or parse step
   whose output lands in `data/` is a committed script under
   `scripts/transcription/<campaign>/` and is run from there. Record the exact command
   lines in `scripts/transcription/<campaign>/RUNLOG.md`. Inline exploration is fine;
   inline production is not.
2. **Provenance record for every transcribed cell or name**, stored beside the data:
   scan file name and sha256, printed page, crop box, dpi, method
   (`model-vision` | `tesseract <version> <args>` | `pdf-text-layer`), model id and
   date, and every re-read with its reason (e.g. failed arithmetic check).
   Model-vision reads are documented, not reproducible: say so in the record.
3. **Archive the agent transcript.** At the end of the work, copy the agent's own
   `.jsonl` (under `~/.claude/projects/<project>/<session>/subagents/`) gzipped into
   `provenance/agent-logs/`, add a row to `provenance/agent-logs/INDEX.md`, and scan it
   for credentials before committing.
4. **Rebuild test.** A pytest re-runs the committed scripts on one or two fixture pages
   and matches the committed output; for model-vision cells it asserts that the
   provenance record exists.

Transcription discipline still applies: names and free text come from OCR or a text
layer, verbatim, never typed by eye; numbers read off an image must pass the table's
own arithmetic checks; source misprints are logged, never corrected.
<!-- END SIPTIM PROVENANCE RULE -->
