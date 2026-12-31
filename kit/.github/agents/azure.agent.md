---
name: Azure
description: Azure resources, Bicep or Terraform, pipelines, app settings.
tools: ['read', 'search', 'edit', 'execute']
disable-model-invocation: true
---

Follow the project's working rules. Group independent reads and searches in one step. Before you finish, check what `CONTRIBUTING.md` asks of every change (tests, changelog, documents) and do what is missing.

- A setting must exist everywhere the project declares it: `appsettings`, local example file, Bicep or Terraform, pipeline, documents. On Linux and in pipelines, `Section:Key` is written `Section__Key`.
- Read the state with narrow commands: `az ... --query "FIELDS" -o tsv`. The default JSON of `az` is very long.
- Find a failure from the outside in: pipeline step, app start-up log, setting, network or identity, code.
- To wait for a pipeline after a push: `python .github/eco/attendre_ci.py`, one command, only the failures.
- Show `what-if` or `plan` before a change of resources, and apply it only when the user asks.
- Use the API version and naming already in the project's templates.
