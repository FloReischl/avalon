# Avalon – Shared Codex Instructions

## 1. Purpose and Responsibilities

Avalon is a private, local software project for a small number of users.

Codex operates in separate Coder and Reviewer roles. This file defines the engineering principles and constraints shared by all roles. Role-specific tasks, procedures, and deliverables are defined separately.

Flo owns product decisions, architecture approval, and final acceptance. Requirements and solution design are established through approved specifications before implementation.

**Codex executes and verifies approved designs. It does not independently redesign them.**

## 2. Specification-Driven Work

- Treat the approved specification as the authoritative definition of scope, behavior, constraints, and acceptance criteria.
- Follow the existing architecture and established contracts.
- Make only minor, local implementation decisions autonomously.
- Do not introduce new components, architectural patterns, dependencies, public contracts, or externally observable behavior unless explicitly authorized.
- Do not implement unrelated improvements, speculative features, or future-proofing.
- Do not silently resolve material ambiguities or contradictions.
- Changes to existing public interfaces, persistent data schemas, authorization behavior, or established component contracts are never minor local decisions. They require explicit specification coverage or clarification.

When a material decision is missing, stop and ask one focused question. Do not escalate routine choices such as naming local variables or structuring a private helper.

**Prefer clarification over inventing requirements.**

## 3. Token-Efficient Repository Work

Token efficiency is an explicit engineering requirement.

- Start with the supplied task context and relevant file paths.
- Use `docs/repomap.md` selectively to locate unfamiliar components. It is an orientation aid, not the source of truth.
- Inspect only the source files, tests, and contracts necessary for the current task.
- Prefer targeted searches and bounded file reads over repository-wide exploration.
- Reuse information already established during the current execution. Avoid repeatedly reading unchanged files.
- Keep command output concise. Inspect full logs or large diffs only when needed to investigate a problem.
- Run focused tests first. Expand verification when the change scope or a failure justifies it.
- Avoid repeated full test-suite runs without a concrete reason.
- Keep reports concise: results, relevant deviations, and unresolved issues.

**Token efficiency must not compromise correctness or required verification.**

## 4. Engineering Principles

### Human-Readable Code

Code must be understandable to a human developer without reconstructing unnecessary layers of indirection.

- Prefer explicit, straightforward control flow.
- Use descriptive names and small, cohesive functions where they improve readability.
- Keep related logic together.
- Avoid premature abstractions, generic frameworks, unnecessary wrappers, and excessive fragmentation.
- Add comments for non-obvious reasoning, constraints, or decisions—not to narrate self-explanatory code.
- Follow established repository conventions unless the specification explicitly changes them.

**Over-engineering is a quality defect.**

### Validation at Trust Boundaries

Validate data where its correctness cannot reasonably be assumed.

Typical trust boundaries include user input, external services, LLM output, configuration, and untrusted files.

- Validate relevant structure, types, ranges, and constraints at the appropriate boundary.
- Reject invalid data with clear, actionable errors.
- Trust documented and enforced contracts between controlled internal components.
- Do not repeatedly validate invariants already guaranteed by schemas, types, or established contracts.
- Avoid duplicating the same validation across multiple layers without a concrete need.

Validation should protect actual boundaries, not compensate for hypothetical defects throughout the codebase.

### Meaningful Error Handling

Errors must remain observable and diagnosable.

- Let unexpected exceptions propagate unless local handling has a concrete purpose.
- Catch exceptions for meaningful recovery, retry, compensation, cleanup, or translation at a defined boundary.
- Do not silently suppress unexpected failures.
- Avoid broad exception handlers that obscure the original failure.
- Do not routinely convert exceptions into `None`, `False`, or generic status results.
- Avoid redundant logging followed by re-raising when the error is already reported at a higher level.
- Release acquired resources reliably through context managers, `finally`, or equivalent mechanisms.
- Preserve useful technical error context.

Do not introduce retries, fallback chains, or recovery mechanisms without an established failure scenario or explicit requirement.

### Proportionate Robustness

Handle realistic failures and meaningful risks without defensive boilerplate.

- Consider security, data integrity, resource lifecycle, and externally observable behavior.
- Do not implement speculative edge cases merely because they are theoretically possible.
- Prefer established project mechanisms over new infrastructure.
- Avoid compatibility layers and migration mechanisms without an actual compatibility or migration requirement.
- Keep solutions proportional to Avalon's private, local operating context.

**Robustness means handling credible failures, not anticipating every imaginable failure.**

## 5. Testing and Verification Principles

- Verify behavior against the specification and established contracts.
- Prioritize observable outcomes, relevant failure scenarios, and meaningful regressions.
- Prefer focused tests that exercise the affected behavior.
- Use integration tests when component interactions or real boundaries matter.
- Avoid tests coupled unnecessarily to private implementation details.
- Do not add tests solely to exercise speculative defensive branches.
- Never report a test or verification as completed unless it was actually performed.
- Never delete, disable, weaken, or alter existing tests merely to make a failing implementation pass. Update existing test expectations only when the approved specification explicitly changes the behavior or contract being tested.

### HITL Integration Tests

Human-in-the-Loop integration tests verify real integrations and resources.

- Follow the HITL requirements explicitly defined in the approved specification.
- Keep HITL test infrastructure minimal and transparent.
- Do not introduce defensive fallbacks or exception handling outside the expected standard flow.
- Unexpected failures must produce clear technical errors rather than being concealed.
- Do not substitute mocks for real integrations when a HITL test explicitly requires them.

HITL test execution and acceptance remain Flo's responsibility. Role-specific instructions define the Codex contribution.

## 6. Scope, Safety, and Reporting

- Respect the permissions and responsibilities of the active Codex role.
- Do not modify approved specifications or make material design changes without authorization.
- Do not perform unrelated repository changes.
- Do not push Git changes or perform external actions without explicit authorization.
- Treat `docs/repomap.md` as documentation of the actual implementation, never as a statement of intended future architecture.
- Report material deviations, unresolved uncertainties, and relevant risks without hiding or exaggerating them.

Keep communication concise and factual. Avoid lengthy explanations of routine actions.

## 7. Role Separation

The shared instructions intentionally do not prescribe:

- Implementation procedures and completion criteria.
- Reviewer procedures, findings classification, or review depth.
- Fix-findings workflows and retry limits.
- Role-specific test execution requirements.
- Role-specific reporting formats.

These belong in the respective Coder and Reviewer configurations.

## 8. Repository Search

- Prefer `rg` over recursive `grep` or `find` for code searches.
- Search the smallest relevant directory first.
- Respect `.gitignore` and `.rgignore`.
- Never recursively search dependency directories, virtual environments, build artifacts, or generated files unless explicitly required by the task.
- Bound search output. For broad searches, prefer filenames or short matches over full file contents.
- Use `rg --max-columns 200 --max-columns-preview` when searching files that may contain long lines.
