# Template — Claude Code execution packet

```
# Packet <BATCH-ID> — <name>
Prepared <date> against commit <sha> on branch <branch>. Planbook: <path>, section 6.

## 0. Read first
<CLAUDE.md; the contract files; the batch specification>. Every hard rule in CLAUDE.md applies.

## 1. Goal and final state
<Two or three sentences: what is true at the end that is not true now. What must remain unchanged.>

## 2. Shared contract (authoritative)
<Exact data shapes, signatures, table definitions, header names.>
If any assumption here turns out false in the code, STOP the subtasks that depend on it and report.
Do not invent an alternative.

## 3. Files
May change:        <explicit list or directories>
Must not change:   <explicit list>
Owner-only:        <files or functions> — create the file with the signature, a docstring stating the
                   contract, `raise NotImplementedError("owner")`, and the tests the owner specified.

## 4. Subtasks, in order
<ID>.1 <concrete instruction with file names and expected behaviour>
<ID>.2 …
(Combine edits freely. Make a local commit at natural seams, two to four per batch, so a failure can be bisected; no ceremony per subtask.)

## 5. Tests to write alongside
<per subtask: test file, cases, what each asserts>

## 6. Cheap checks allowed while implementing
<lint on changed files; type check on a module; one focused test file>. Do not run the full gate after
every edit.

## 7. End-of-batch verification (run once, at the end; paste full outputs)
<commands>
Expected: <what passing looks like>.

## 8. Report (write to planning/v2/reports/<BATCH-ID>.md)
- Changed files, with one line each
- Decisions made that the packet did not dictate
- Deviations from the packet and why
- Known limitations and anything left as a stub
- Errors met and how they were resolved
- Commands run and their results
- Anything that looked wrong but was out of scope

## 9. Hard rules for this packet
- No paid model calls, cloud commands, pushes, deletions of data, or outreach.
- Never edit gold, pre-registration or calibration files; never weaken an assertion to make a test pass.
- No unrelated refactors. No new dependencies beyond: <list or "none">.
- Generated tests passing is not success: the end-of-batch verification and the owner's review are.
```
