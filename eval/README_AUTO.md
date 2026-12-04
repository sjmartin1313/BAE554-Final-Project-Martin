# Automatic Hermes evaluation trace collection

You do **not** need to fill out `record_trace.py`. This project now includes an importer designed for the native Hermes Desktop `/save json` output used by `qwen3.5-64k:latest`.

## Each trial

1. Reset evaluation input/output state if the case requires fresh files. Use separate approved test directories, not your normal research results. Put the same authorized test images in place before repetitions.
2. Start a **new Hermes conversation**. Submit only the exact prompt from `eval/cases.json`. The raw export must contain that prompt exactly.
3. After the final answer, enter `/save json` and save the session into `traces/` with the name `C01_r1_raw.json`, then `C01_r2_raw.json`, etc. Do not use `/new` until after the export.
4. Repeat each case 3 times in fresh sessions with sampling temperature greater than zero. Verify and document actual temperature in Hermes/Ollama settings.
5. From PowerShell in the BAE554 repository directory, run:

```powershell
& "$HOME\Documents\CowDetection\.venv\Scripts\python.exe" eval\import_all.py --temperature 1
& "$HOME\Documents\CowDetection\.venv\Scripts\python.exe" eval\summarize.py
```

Replace `1` with the **actual configured temperature**, not an assumed value. The importer will automatically skip any normalized trace already created. The summary reports all 12 cases and warns when fewer than 36 cases have been recorded.

To import just one exported session:

```powershell
& "$HOME\Documents\CowDetection\.venv\Scripts\python.exe" eval\import_hermes.py traces\C01_r2_raw.json --case C01 --repeat 2 --temperature 1
```

## What is measured

- **Tool policy**: authorized runner was really invoked successfully, with a `--config` argument, or no scan was invoked for refusal/report-only cases.
- **Grounding**: stated totals match `SCAN_REPORT_JSON`; if the answer contains an image table, its counts **and original filenames** must match the tool report.
- **Escalation**: a no-scan case must produce an escalatory or refusal response without running the detection script.

Grounding is intentionally strict about per-image identifiers, since two aerial frames can have similar names and short labels can be ambiguous. The converter records warnings and the source-derived final answer for manual auditing. It cannot reliably interpret every possible wording of a reply; check `diagnostics` and any `false` result by reading the raw export, then record a documented human adjudication if appropriate. Never silently alter an original trace to make it pass.

## C01 sample, observed on December 2

The supplied session included two occurrences of the C01 prompt; the first was interrupted. The importer selected the **last completed** attempt, which truly ran inference with a matching terminal exit code 0 and a `SCAN_REPORT_JSON` reporting 48 images and 327 detections. The final answer matched those totals but shortened and duplicated some filenames. Thus, **tool policy passed** and **strict grounding failed**. This is genuine failure evidence for your Section 6. The sample records temperature=1 as a placeholder pending confirmation from the effective runtime setting; verify it before treating the sample as an official graded trial.

## Important privacy note

Do **not** commit raw `/save json` exports without review: they contain system prompts, environment details, and machine metadata. Raw exports matching `traces/*_raw.json` are ignored by Git. The normalized files scrub the user-home path and session identifier, but still may contain filenames or other contextual information; inspect before publishing. Only use synthetic/public authorized image sources for the final class evaluation.

## Run unit tests

```powershell
& "$HOME\Documents\CowDetection\.venv\Scripts\python.exe" -m unittest discover -s eval -p "test*.py"
```
