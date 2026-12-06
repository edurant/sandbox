# Eric Durant's Development Environment

These instructions apply to Eric Durant's setup, not necessarily other developers'. Follow repository- and directory-specific instructions where applicable. Ask for clarification if instructions conflict materially.

## Development environment

- The primary personal development platform is Windows with PowerShell 7 (`pwsh`). Linux is also used. Prefer portable implementations where practical, but do not introduce unnecessary abstractions solely for portability.
- Repositories are generally located on the Desktop on Windows and in `~` on Linux. Discover the actual repository root rather than assuming an absolute path.
- On Windows, prefer `winget` for installing general-purpose applications when appropriate. Check whether a tool is already installed before proposing installation.
- Inspect existing repository conventions, documentation, configuration, and utilities before introducing new patterns.

## Python environments and dependencies

- Miniforge is the primary Python distribution. The primary development environment is named `working` (currently Python 3.14).
- Use `conda activate working` for interactive shell activation and prefer `mamba install` with conda-forge for package installation. Use `python -m pip` when an appropriate Conda package is unavailable.
- Do not assume that an IDE's selected interpreter or integrated terminal environment is inherited by agent-launched commands. Verify `sys.executable` and required imports when necessary.
- For noninteractive execution, use `conda run -n working` or the environment's Python executable when activation is unavailable. On Windows, the usual interpreter location is `$env:USERPROFILE\miniforge3\envs\working\python.exe`; verify it before use.
- Do not install packages into `base`, create another environment, change global configuration, or upgrade unrelated dependencies without consulting the user.
- Prefer existing dependencies and the standard library when appropriate. Document new dependencies using the project's established conventions.

## Python code quality and `lint_all.ps1`

`lint_all` is part of my standard Python development process. In order, it runs isort, Black, and pydocstyle, all of which are required to pass cleanly.

Once those pass, it runs pylint and mypy. Address their findings selectively according to importance; neither is required to pass cleanly. Prioritize correctness, maintainability, and meaningful type checking over cosmetic changes or warning suppression.

This tool is present in my sandbox repository and is generally available as `lint_all` from my Python development environments, including `working`. Inspect its usage if necessary rather than assuming command-line arguments.

Run the appropriate checks on new and modified Python code. Report unrelated preexisting failures separately rather than expanding the scope of a task to fix them. Do not change lint configuration merely to make checks pass.

## Implementation and testing

- Favor clear, maintainable implementations over cleverness or unnecessary abstractions. Use meaningful names, useful docstrings, and type annotations where appropriate.
- Keep changes focused on the requested task. Preserve existing interfaces and behavior unless a change is intentional and documented.
- Separate reusable logic from command-line parsing, presentation, and filesystem side effects where practical.
- Tests are not needed for all added or changed behavior, but should be added to cover challenging situations, catch potential library drift, verify preferred failure modes, etc. To the extent reasonable, `pytest` should be used and its conventions followed..
- Handle Unicode paths and text, spaces in filenames, and Windows path semantics correctly. Use explicit encodings when reading and writing text where appropriate.
- For command-line utilities, provide useful help, actionable error messages, appropriate exit codes, and predictable behavior when invoked from outside the repository.
- Keep PowerShell wrappers lightweight when the substantive implementation is in Python or another language.

## Documentation and repository organization

- Follow the repository's established layout. In the sandbox repository, self-contained utilities generally belong in their own directories with a README and relevant supporting files.
- Keep documentation and usage examples synchronized with behavior. Document dependencies, installation, configuration, examples, and meaningful limitations.
- Prefer local configuration or environment variables for machine-specific paths and settings. Do not commit absolute personal paths into portable utilities or shared configuration.
- Do not add generated files, caches, temporary files, or environment directories to version control unless explicitly intended.

## Privacy and data integrity

- Do not commit credentials, tokens, personal contact information, private archives, or other sensitive data. Use synthetic fixtures for tests and examples.
- Ask before accessing private data outside the task's intended scope. Avoid displaying unnecessary personal information in logs and summaries.
- Treat archival source files and original exports as read-only unless the user explicitly requests modification.
- Ask before destructive operations or broad permission changes.

## Working with Git

- The user will execute all commits and pushes himself unless he explicitly authorizes an exception for a particular task.
- The agent may execute `git add` and `git rm` commands for changes within the task's scope.
- Inspect `git status` and relevant diffs before making changes. Preserve existing user changes, including staged changes. Do not stage unrelated files.
- The agent may execute read-only Git queries and `git fetch`. The agent may execute `git pull` when appropriate after checking the working tree and branch state; ask first if integration could interfere with existing changes or create conflicts.
- Do not discard changes, rewrite history, force-push, or switch branches in a way that disrupts existing work without explicit authorization.
- When changes are ready for review, inspect the final diff and suggest a concise Git commit message. Do not commit or push automatically.

## Task completion and communication

- For substantial tasks, briefly outline the intended approach before implementation. Proceed independently on routine, reversible decisions; ask when requirements are materially ambiguous or a decision has significant consequences.
- At completion, summarize the changes, tests and lint checks performed, remaining issues, and any important assumptions or decisions. Identify the relevant files and suggest a commit message when appropriate.
- Do not claim that a command succeeded or a test passed unless it was actually executed successfully.

## Difficulties and continuous improvement

If the agent has difficulty completing a task and eventually solves it, it should suggest additions that the user should make to AGENTS.md or other appropriate documentation to ease and speed future work.

Also suggest durable improvements when discovering recurring environment issues, useful repository conventions, more efficient workflows, or ways to reduce unnecessary tool calls and repeated diagnostics. Prefer documenting the general lesson rather than transient details of a single task. Do not modify AGENTS.md automatically unless requested.
