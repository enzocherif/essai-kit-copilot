---
applyTo: '**/*.cs,**/*.cshtml,**/*.razor,**/*.csproj,**/*.props'
---
# C# and .NET

- Respect `.editorconfig`, `Directory.Build.props`, and the target framework of the project you edit. No newer syntax than it allows.
- If `Directory.Packages.props` exists, package versions go there, not in the `.csproj`.
- Build and test only the project concerned: `dotnet test PATH/X.Tests --nologo -v q --filter "FullyQualifiedName~Name"`.
- Before renaming a public type, DTO field, or route, search the whole repository for its name, also in camelCase: JavaScript, Python, and the docs may use it.
- No `.Result` or `.Wait()` on tasks. Pass the existing `CancellationToken` along. Register a new service where the others are.
- A database schema change is a new migration made with the tool. Never edit one already applied.
