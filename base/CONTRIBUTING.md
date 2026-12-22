# Working on Quillfern

## Code

- File-scoped namespaces, nullable enabled, no `!` to silence a warning except on EF navigations.
- Controllers stay thin: they translate HTTP and call one service. Rules live in `Quillfern.Services` or
  `Quillfern.Domain`.
- A refused operation is a domain exception (`Domain/Exceptions`). `ApiExceptionHandler` turns it into a
  problem response; controllers do not build error bodies.
- Time comes from the injected `TimeProvider`, never from `DateTime.Now` or `DateTime.UtcNow`.
- Every async method takes a `CancellationToken` and passes it on. One exception: once something has happened
  outside of our database (deposit taken, message sent), writing it down or undoing it must not be cancelled,
  so that step runs with `CancellationToken.None`.
- Rules on money, time, access and exports are in `docs/`. When code and docs disagree, the docs win.

## Database

- The schema is made of numbered scripts in `src/Quillfern.Services/Schema`. They run in order at start-up and each
  runs once per database (`SchemaUpgrader`). Depots have been live since script 0001: never edit a script that
  exists, add the next one.
- Property names match column names. Dates and times are UTC, in columns whose name ends in `Utc`.

## Tests and history

- New behaviour comes with a test in `tests/Quillfern.Tests`. Existing tests are not edited to make a change pass.
- Add a line under "Unreleased" in `CHANGELOG.md`.
- No new NuGet package without asking first.
