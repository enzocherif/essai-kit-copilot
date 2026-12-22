using System.Data;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace Quillfern.Services.Data;

/// <summary>Runs the scripts of the Schema folder which this database has not seen yet, in the order of their names.</summary>
public sealed class SchemaUpgrader(QuillfernDbContext db, TimeProvider time, ILogger<SchemaUpgrader> logger)
{
    private const string Prefix = "schema/";

    public static IReadOnlyList<string> ScriptNames { get; } = typeof(SchemaUpgrader).Assembly
        .GetManifestResourceNames()
        .Where(name => name.StartsWith(Prefix, StringComparison.Ordinal))
        .Select(name => name[Prefix.Length..])
        .Order(StringComparer.Ordinal)
        .ToList();

    public void Upgrade()
    {
        var connection = (SqliteConnection)db.Database.GetDbConnection();
        if (connection.State != ConnectionState.Open)
        {
            connection.Open();
        }

        Execute(connection, null, "CREATE TABLE IF NOT EXISTS SchemaScripts (Name TEXT PRIMARY KEY, AppliedAtUtc TEXT NOT NULL)");

        foreach (var name in ScriptNames)
        {
            using var transaction = connection.BeginTransaction();
            if (IsApplied(connection, transaction, name))
            {
                continue;
            }

            Execute(connection, transaction, Read(name));
            using (var journal = connection.CreateCommand())
            {
                journal.Transaction = transaction;
                journal.CommandText = "INSERT INTO SchemaScripts (Name, AppliedAtUtc) VALUES ($name, $at)";
                journal.Parameters.AddWithValue("$name", name);
                journal.Parameters.AddWithValue("$at", time.GetUtcNow().UtcDateTime);
                journal.ExecuteNonQuery();
            }

            transaction.Commit();
            logger.LogInformation("Schema script {Script} applied", name);
        }

        connection.Close();
    }

    private static bool IsApplied(SqliteConnection connection, SqliteTransaction transaction, string name)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = "SELECT COUNT(*) FROM SchemaScripts WHERE Name = $name";
        command.Parameters.AddWithValue("$name", name);
        return (long)command.ExecuteScalar()! > 0;
    }

    private static void Execute(SqliteConnection connection, SqliteTransaction? transaction, string sql)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = sql;
        command.ExecuteNonQuery();
    }

    private static string Read(string name)
    {
        using var stream = typeof(SchemaUpgrader).Assembly.GetManifestResourceStream(Prefix + name)
            ?? throw new InvalidOperationException($"Script {name} is missing.");
        using var reader = new StreamReader(stream);
        return reader.ReadToEnd();
    }
}
