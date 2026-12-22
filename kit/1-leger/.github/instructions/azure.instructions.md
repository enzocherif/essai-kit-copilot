---
applyTo: '**/*.bicep,**/*.tf,**/azure-pipelines*.yml,**/.github/workflows/*.yml,**/host.json,**/local.settings*.json,**/appsettings*.json,**/azure.yaml,**/Dockerfile'
---
# Azure and configuration

- Never deploy, delete, or change a cloud resource yourself. Give the user the exact command and what it will change. Read-only commands and `what-if` or `plan` are fine.
- Never write or print a secret, key, or connection string. Follow what the project already does: managed identity, Key Vault reference, or user secrets.
- A new setting must exist everywhere the project declares settings: `appsettings`, local example file, Bicep or Terraform, pipeline, docs. List the places you updated.
- On Linux and in pipelines, `Section:Key` is written `Section__Key`.
