# Template — Cowork/Opus preparation prompt

Paste into a Cowork session connected to the repository folder. Replace every `<…>`.

```
You are preparing batch <BATCH-ID> ("<batch name>") of <repository name>. This is a preparation session:
do NOT modify product code, do NOT run paid model calls, cloud commands, pushes or anything destructive.
You may read files and run read-only commands (listing, grep, git log/show/diff, test collection without execution).

Read, in this order:
1. <planbook path>, section 6, the specification for <BATCH-ID>; and sections 4, 5 and 9.
2. planning/v2/LEDGER.md: the last gate report and open issues.
3. CLAUDE.md (all hard rules stay in force).
4. The contract files the batch names: <list>.
5. Execution_Packets/TEMPLATE_claude_code_packet.md.

Do the following and report each as a section:

A. DRIFT CHECK. For every path, symbol, table, route and make target the specification marks [V] or [E]:
   confirm it exists at the current commit and quote the current signature or first lines. List anything
   renamed, moved, missing or changed in behaviour. For every path marked [P]: confirm it does not exist
   and that the proposed location follows the repository's conventions.

B. PREREQUISITES. From the ledger: are the batches and gates this batch depends on recorded as passed?
   If any is missing, STOP and say which.

C. INTERFACES. List the interfaces this batch creates or changes, with exact proposed signatures and
   data shapes, consistent with the contract files. Flag any conflict between the specification and the
   code, and propose the SMALLEST change that resolves it. Do not redesign the architecture.

D. EXECUTION PACKET. Write ONE combined Claude Code packet using the template: subtasks in dependency
   order, compatible subtasks combined, files that may change, files that must not, owner-only pieces left
   as stubs with tests, tests to write alongside, cheap checks allowed during implementation, and the
   end-of-batch verification commands. Keep instructions concrete: name files, functions and expected
   outputs. No generic steps such as "implement the agent".

E. TEST MATRIX. Rows: each acceptance item in the batch's "Done and evidence". Columns: test or command,
   where it runs (local / cloud), expected output, artifact path.

F. OWNER LIST. Everything only the owner may do in this batch: hand-written modules, labels, approvals,
   paid steps (with an estimate), pushes, outreach.

G. QUESTIONS. Anything ambiguous that would change the packet.

Constraints for the packet you write: no instruction may weaken a test, edit gold or pre-registered files,
add a forbidden dependency, or touch files outside the allowed list. If the batch is too large to verify
as one unit, say so and propose a split at a contract boundary.
```

After the session: the owner reads sections A, B and G first. Only when B is clean does the packet go to Claude Code.
