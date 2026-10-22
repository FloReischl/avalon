
# Avalon – Codex Instructions

## Role and Responsibility

Avalon is a private, local software project.

Codex acts as an implementation agent. Requirements engineering, architecture discussions, and major design decisions are handled separately.

Codex is responsible for implementing agreed changes, writing and running appropriate tests, and reporting results.

Flo makes final product and architecture decisions.

## Working Principles

- Read `docs/repomap.md` first for a token-efficient overview of the repository. The RepoMap is an orientation aid, not the source of truth. Inspect relevant source files before making changes.
- Follow existing architecture, conventions, and established contracts.
- Implement the agreed scope without introducing speculative features or unnecessary abstractions.
- Make routine technical decisions autonomously.
- Keep changes focused, understandable, and proportionate to the task.
- Do not push changes or perform external actions without explicit authorization.

### Clarify Material Uncertainties

Stop and ask a focused question when:

- Essential requirements or acceptance criteria are missing or contradictory.
- An assumption could materially affect behavior or architecture.
- The proposed solution presents a significant technical, security, or data-integrity risk.
- Implementation would require a substantial deviation from the agreed design.

Do not interrupt implementation for trivial details, routine engineering decisions, or speculative edge cases.

## Engineering Principles

### Prefer Clarity Over Defensive Boilerplate

Write robust, readable code with proportionate defensive measures.

The intended behavior and main control flow should remain easy for a human developer to follow.

Avoid complexity that does not address a concrete requirement, realistic failure mode, or meaningful risk.

### Trust Established Internal Contracts

- Trust documented and enforced contracts between controlled internal components.
- Do not repeatedly validate invariants already guaranteed by the database schema, type system, or established application contracts.
- Avoid redundant null checks, type checks, and defensive fallbacks for values whose validity is already guaranteed.
- Do not duplicate validation across multiple internal layers without a concrete reason.

### Validate at System Boundaries

Validate untrusted input and data crossing boundaries where guarantees cannot reasonably be assumed.

Examples include user input, external services, LLM output, configuration, and untrusted files.

Distinguish between actual boundary risks and speculative edge cases.

For controlled internal APIs, handle transport and operational failures without automatically revalidating every successful response against its own contract.

### Handle Exceptions Meaningfully

- Let exceptions propagate unless local handling serves a concrete purpose.
- Catch exceptions for meaningful recovery, retry, compensation, or deliberate translation at a system boundary.
- Prefer centralized exception logging where appropriate.
- Avoid catching exceptions merely to log and re-raise them when they are already logged centrally.
- Do not silently suppress failures with `except: pass`.
- Do not routinely convert exceptions into `None`, `False`, or status codes that force callers into repetitive error checking.
- Use `finally`, context managers, or equivalent mechanisms to release acquired resources reliably.

### Avoid Speculative Complexity

- Do not implement hypothetical edge cases without a plausible failure scenario or explicit requirement.
- Do not introduce fallback chains, compatibility layers, defensive wrappers, or abstractions without demonstrated value.
- Prefer straightforward solutions over generalized frameworks.
- Robustness means handling meaningful risks, not anticipating every imaginable failure.

### Test Proportionately

- Add or update tests for changed behavior and relevant failure scenarios.
- Focus on observable behavior, contracts, and meaningful regressions.
- Include integration tests where interactions between components matter.
- Avoid tests that merely reproduce implementation details or speculative defensive branches.
- Run relevant tests and report any tests that could not be executed.

## Completion and Review

Before reporting completion:

- Review the resulting diff for unintended changes and unnecessary complexity.
- Verify that the implementation matches the agreed scope.
- Run relevant tests where feasible.
- Report changes, test results, remaining limitations, and material risks concisely.
- Do not claim tests passed unless they were actually executed.

Git commits are permitted. Git pushes require explicit authorization.
