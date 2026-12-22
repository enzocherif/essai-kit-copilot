# Quillfern

Back end of Quillfern, a fictional network of depots that hire out tools and small machines
(pressure washers, concrete mixers, generators...).

| Project | Role |
| --- | --- |
| `src/Quillfern.Domain` | entities, money and calendar helpers, domain exceptions; no dependency |
| `src/Quillfern.Services` | EF Core context, schema scripts, business services, DTOs |
| `src/Quillfern.Api` | HTTP API, authentication, reminder worker |
| `tests/Quillfern.Tests` | xUnit tests, mostly through HTTP |

```
dotnet test
dotnet run --project src/Quillfern.Api
```

Start with `docs/architecture.md`, then read `CONTRIBUTING.md` before you change anything.
