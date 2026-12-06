# Eric Durant's Environment

These instructions apply to Eric Durant's setup, not necessarily other developers'.

## `lint_all.ps1`

`lint_all` is part of my standard python development process. In order, it runs isort, black, and pydocstyle, all of which are required to pass clean.

Once those pass, it runs pylint and mypy. These issues should be selectively fixed depending on how important they are. It is not required that these pass clean.

This tools is present in my sandbox repo and is generally aliased, etc., so it can be executed as `lint_all` from my python development environments, including the primary `working` environment.

## Repo working directory structure

The user keeps repos on the Desktop (Windows) or in ~ (Linux).

## Working with git

* The user will execute all commits and pushes himself.
* The agent may execute git add and rm commands.
* The agent may execute commands that query the remote or bring local into better sync with remote (e.g., fetch and pull).
* When the agent thinks changes are ready to commit, it should suggest a git commit message.

## Difficulties and Continuous Improvement

If the agent has difficulty completing a task and eventually solves it, it should suggest additions that the user should make to AGENTS.md, etc. to ease and speed future work.
