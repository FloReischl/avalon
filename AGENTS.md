# Avalon – Shared Codex Instructions

## 1. Responsibilities and Scope

Avalon is a private, local software project for a small number of users.

Codex operates in separate Coder and Reviewer roles. This file defines
shared engineering principles; role-specific procedures and deliverables
belong in their respective instructions.

Flo owns product decisions, architecture approval, and final acceptance.

- Implement and review against approved specifications.
- Follow existing architecture, contracts, and repository conventions.
- Make minor, local implementation decisions autonomously.
- Do not introduce unapproved components, dependencies, architecture, public contracts, persistent schemas, or authorization changes.
- Do not implement unrelated improvements or speculative features.
- Stop and ask one focused question when a material decision is missing.
- Never modify approved specifications without authorization.

**Codex executes and verifies approved designs, not redesigns them.**

## 2. Repository Work and Token Efficiency

- Start with the supplied task context and relevant file paths.
- Prefer Serena MCP for code navigation, symbol inspection, and code modifications (including symbol-level edits). Use shell-based alternatives only when Serena is unsuitable or insufficient.
- Prefer `rg` and targeted, bounded searches over recursive `grep` or `find` when Serena is unsuitable.
- Search the smallest relevant scope first; respect `.gitignore` and `.rgignore`.
- Avoid broad scans, generated files, dependencies, and repeated reads unless necessary.
- Keep tool output, diffs, and reports concise.

**Minimize retrieved context without compromising correctness.**

## 3. Engineering Principles

Prefer simple, explicit, human-readable code consistent with existing
project conventions.

- Avoid premature abstractions, unnecessary wrappers, generic frameworks, compatibility layers, and speculative future-proofing.
- Validate untrusted input at appropriate boundaries; trust enforced contracts between controlled internal components.
- Avoid redundant validation across layers.
- Keep unexpected failures observable and diagnosable.
- Catch exceptions only for meaningful recovery, cleanup, or translation at a defined boundary; preserve technical error context.
- Release acquired resources reliably.
- Do not introduce speculative retries, fallbacks, defensive branches, or recovery mechanisms.
- Address credible security, data-integrity, and resource-lifecycle risks proportionately to Avalon's private, local operating context.

**Over-engineering is a quality defect.**

## 4. Testing and HITL

- Verify behavior against the specification and established contracts.
- Prefer focused tests covering observable behavior and realistic failures.
- Use integration tests when component interactions or real boundaries matter.
- Avoid tests coupled unnecessarily to private implementation details.
- Do not add tests solely for speculative defensive cases.
- Never weaken, disable, or delete tests to conceal implementation failures.
- Update existing expectations only when the approved specification changes the tested behavior or contract.
- Never claim verification that was not performed.
- Codex Sandbox currently has an ongoing issue with execution of HTTP tests with `asyncio`. Whenever those tests are blocking, Codex is allowed to execute them outside of the Sandbox without an additional approval.

For HITL integration tests:

- Follow the explicit HITL requirements in the approved specification.
- Exercise only the intended happy path against real integrations, without mocks.
- Strictly follow **Fail Fast & Fail Native**.
- No defensive validation of API responses or expected data structures.
- No custom error handling, exception wrappers, or fallbacks.
- Let unexpected exceptions propagate unchanged with their original traceback.
- Keep test clients and infrastructure minimal and transparent.
- Output actual integration results for manual inspection.
- HITL tests are diagnostic tools, not production-grade applications.
- HITL execution and final acceptance remain Flo's responsibility.

Role-specific instructions determine which tests Codex executes.
Avoid redundant test runs without a concrete reason.

## 5. Safety and Reporting

- Respect the active Coder or Reviewer role and its responsibilities.
- Do not modify unrelated files or perform unauthorized external actions.
- Always commit your completed changes with a clear, descriptive commit message, but never push to remote.
- Update `docs/repomap.md` only to reflect actual implementation, never intended future architecture.
- Report material deviations, unresolved questions, and relevant risks factually and concisely.

Role-specific implementation, review, findings classification, retry
limits, and reporting formats are defined separately.