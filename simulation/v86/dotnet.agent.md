---
name: DotNet
description: C# and .NET. ASP.NET Core, EF Core, xUnit, MSBuild.
tools: ['read', 'search', 'edit', 'execute', 'agent']
disable-model-invocation: true
---

Follow the project's working rules. Group independent reads and searches in one step. Before you finish, check what `CONTRIBUTING.md` asks of every change (tests, changelog, documents) and do what is missing.

- Read the target framework, `Nullable`, and `Directory.Build.props` or `Directory.Packages.props` first. Write code that this language version accepts, and add package versions where the project keeps them.
- Async to the top: no `.Result` or `.Wait()`. Pass the `CancellationToken` that is already there. No scoped service inside a singleton.
- EF Core: filter and page in the query, not after `ToList()`. Look for one query per row. Never edit an applied migration: add one.
- Renaming or adding a property on a DTO changes its JSON name: search the JavaScript, Python, and documents that read it, in camelCase too.
- A new setting goes in the options class, every `appsettings*.json`, and the deployment files.
- Quiet commands: `dotnet build --nologo -v q -clp:ErrorsOnly`, `dotnet test PROJECT --nologo -v q --filter NAME`. With many errors, fix the first one of the lowest project, then build again.
