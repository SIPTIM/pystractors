# Contributing

`pystractors` collects independent extractors for TIM archive materials.
Multiple people/agents add extractors in parallel — this doc is the contract
that keeps that from colliding.

## Workflow

Never push directly to `main`. Branch, PR, review, merge.

```bash
gh repo clone SIPTIM/pystractors   # or: cd existing clone, git pull
cd pystractors
git checkout -b extractor/<name>

# ... add pystractors/extractors/<name>.py + tests/test_<name>.py ...

git add -A && git commit -m "Add <name> extractor"
git push -u origin extractor/<name>
gh pr create --title "Add <name> extractor" --body "what it extracts, from where, recipe used"
```

## Rules for a new extractor

1. **One file under `pystractors/extractors/<name>.py`, one test file under
   `tests/test_<name>.py`.** Keeps extractors independent — two PRs touching
   different extractor files won't conflict.

2. **All archive paths resolve through `TIM_GDRIVE`.** Use
   `pystractors.config.raw_dir(...)` / `processed_dir(...)`. Never hardcode a
   local filesystem path (no `/Users/...`, no absolute Dropbox/GDrive paths)
   in committed code. If your source/output subfolder naming needs a
   different convention than an existing extractor, that's fine — define it
   as a constant at the top of your extractor module, not as a code branch
   inside the shared `config.py`.

3. **Reuse `pystractors.ocr` for anything OCR-based** (`check_toolchain`,
   `render_and_ocr_page`, etc.) rather than re-implementing the
   render→OCR→delete cycle. If your extractor needs OCR behavior the shared
   module doesn't support yet (different DPI/psm defaults are fine as
   function args; a genuinely different toolchain is not), extend `ocr.py`
   in the same PR and say why in the description.

4. **Never leave rendered page images on disk.** Render → OCR → delete, one
   page at a time. A full run is tens of GB of intermediate PNGs if you
   don't clean up — and never write intermediates into a cloud-synced
   folder (Dropbox/GDrive); use local scratch (e.g. `/tmp/...` or a
   `--scratch-dir` arg).

5. **Record the exact recipe in the module docstring**: source path,
   output path, tool + flags + versions if they matter (dpi, psm, lang
   pack), and any manual page-offset/layout quirks discovered from the
   source. Reproducibility is the point of this repo — a future run should
   be able to regenerate identical output from the docstring alone.

6. **Tests must be safe to run against the live archive.**
   - Skip cleanly (`pytest.mark.skipif`) if `TIM_GDRIVE` is unset — don't
     fail CI/other machines that don't have the drive mounted.
   - Never write into the real `Processed/` tree. Use `tmp_path` (pytest
     fixture) for any extraction output, even for a "smoke test" that
     exercises the real source PDFs/images read-only.
   - Prefer a single-page/single-record smoke test over running a full
     extraction in tests — extraction jobs are slow and may already be
     running live elsewhere against the same output directory.

7. **Don't touch another extractor's output directory or manifest.** Each
   extractor owns its own subtree under `Processed/TIM_Archive/` and its own
   `manifest.csv`.

## PR checklist

- [ ] New extractor is one file, doesn't modify unrelated extractors
- [ ] No hardcoded local paths — grep your diff for `/Users/`, `/home/`,
      absolute Dropbox/GDrive paths
- [ ] Tests pass with `TIM_GDRIVE` set, skip cleanly without it
- [ ] Tests don't write into the real `Processed/` tree
- [ ] Docstring records the extraction recipe (source, output, tool
      versions/flags, known quirks)
