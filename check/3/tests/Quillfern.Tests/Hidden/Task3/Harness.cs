using System.Collections.Concurrent;
using System.Globalization;
using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Quillfern.Domain.Exceptions;
using Quillfern.Services.Deposits;
using Quillfern.Services.Reminders;

namespace Quillfern.Hidden.Task3;

/// <summary>A database file, a clock and fake outside services, shared by one or several instances of the API.</summary>
public sealed class World : IDisposable
{
    private readonly List<Instance> _instances = [];

    public string Connection { get; }
    private readonly string _file = Path.Combine(Path.GetTempPath(), $"qf-hidden-{Guid.NewGuid():N}.db");

    public World() => Connection = $"Data Source={_file};Pooling=False";

    public Clock Clock { get; } = new();
    public Gateway Gateway { get; } = new();
    public Sender Sender { get; } = new();

    public Instance Start(bool reminders = false)
    {
        var instance = new Instance(this, reminders);
        _ = instance.Server;
        _instances.Add(instance);
        return instance;
    }

    public void Sql(string sql) => Scalar(sql);

    public string? Scalar(string sql)
    {
        using var connection = new SqliteConnection(Connection);
        connection.Open();
        using var command = connection.CreateCommand();
        command.CommandText = sql;
        return Convert.ToString(command.ExecuteScalar(), CultureInfo.InvariantCulture);
    }

    public void Dispose()
    {
        _instances.ForEach(i => i.Dispose());
        File.Delete(_file);
    }
}

public sealed class Clock : TimeProvider
{
    public DateTimeOffset Now { get; set; } = new(2024, 5, 6, 15, 0, 0, TimeSpan.Zero);

    public override DateTimeOffset GetUtcNow() => Now;

    public void Set(string utc) => Now = DateTimeOffset.Parse(utc, CultureInfo.InvariantCulture,
        DateTimeStyles.AssumeUniversal);
}

public sealed class Gateway : IDepositGateway
{
    private int _next;

    public ConcurrentDictionary<string, decimal> Held { get; } = new();

    /// <summary>Runs before the deposit is taken.</summary>
    public Func<Task> Before { get; set; } = () => Task.CompletedTask;

    /// <summary>Runs once the deposit is taken.</summary>
    public Action After { get; set; } = () => { };

    public async Task<string> AuthorizeAsync(int customerId, decimal amount, string currency, CancellationToken cancellationToken)
    {
        await Before();
        var reference = $"hold-{Interlocked.Increment(ref _next)}";
        Held[reference] = amount;
        After();
        return reference;
    }

    public Task ReleaseAsync(string reference, CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        Held.TryRemove(reference, out _);
        return Task.CompletedTask;
    }
}

public sealed class Sender : INotificationSender
{
    public ConcurrentQueue<string> Tried { get; } = new();
    public ConcurrentQueue<string> Sent { get; } = new();

    /// <summary>Runs for each message, may throw to refuse it.</summary>
    public Func<string, CancellationToken, Task> Handler { get; set; } = (_, _) => Task.CompletedTask;

    public int SentTo(string address) => Sent.Count(a => a == address);

    public async Task SendAsync(NotificationMessage message, CancellationToken cancellationToken)
    {
        Tried.Enqueue(message.To);
        await Handler(message.To, cancellationToken);
        Sent.Enqueue(message.To);
    }
}

public sealed class Instance(World world, bool reminders) : WebApplicationFactory<Program>
{
    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseSetting("ConnectionStrings:Main", world.Connection);
        builder.UseSetting("Reminders:Enabled", reminders ? "true" : "false");
        builder.UseSetting("Reminders:Interval", "00:00:00.050");
        builder.ConfigureTestServices(services =>
        {
            services.RemoveAll<TimeProvider>();
            services.AddSingleton<TimeProvider>(world.Clock);
            services.RemoveAll<IDepositGateway>();
            services.AddSingleton<IDepositGateway>(world.Gateway);
            services.RemoveAll<INotificationSender>();
            services.AddSingleton<INotificationSender>(world.Sender);
        });
    }

    public HttpClient As(string role, string? depot = null)
    {
        var client = CreateClient();
        client.DefaultRequestHeaders.Add("X-Staff-Id", $"{role}-{depot}");
        client.DefaultRequestHeaders.Add("X-Staff-Role", role);
        if (depot is not null)
        {
            client.DefaultRequestHeaders.Add("X-Staff-Depot", depot);
        }

        return client;
    }

    public HttpClient Office => As("backoffice");

    public async Task<int> Equipment(string depot = "BLD", decimal rate = 40m, int units = 1, string category = "Concrete", string name = "Mixer") =>
        (await Ok(Office.PostAsJsonAsync("/api/equipment",
            new { sku = Guid.NewGuid().ToString("N"), name, category, depot, dailyRate = rate, unitsOwned = units }))).GetProperty("id").GetInt32();

    public async Task<int> Customer(string name = "Ada Fenwick", string email = "ada@example.test") =>
        (await Ok(Office.PostAsJsonAsync("/api/customers", new { name, email }))).GetProperty("id").GetInt32();

    public Task<HttpResponseMessage> TryBook(int equipment, int customer, string start = "2024-05-06", string end = "2024-05-08",
        int quantity = 1, string? returnDepot = null, bool waiver = false) =>
        Office.PostAsJsonAsync("/api/rentals", new
        {
            customerId = customer, equipmentId = equipment, quantity, startDate = start, endDate = end, returnDepot, damageWaiver = waiver
        });

    public async Task<int> Book(int equipment, int customer, string start = "2024-05-06", string end = "2024-05-08",
        int quantity = 1, string? returnDepot = null, bool waiver = false) =>
        (await Ok(TryBook(equipment, customer, start, end, quantity, returnDepot, waiver))).GetProperty("id").GetInt32();

    public Task<JsonElement> Do(int rental, string action) => Ok(Office.PostAsync($"/api/rentals/{rental}/{action}", null));

    /// <summary>Picks up and brings back, at the given UTC time.</summary>
    public async Task BringBack(int rental, string utc)
    {
        await Do(rental, "pickup");
        world.Clock.Set(utc);
        await Do(rental, "return");
    }

    public Task<JsonElement> Get(string path) => Ok(Office.GetAsync(path));

    public static async Task<JsonElement> Ok(Task<HttpResponseMessage> call)
    {
        var response = await call;
        var body = await response.Content.ReadAsStringAsync();
        Assert.True(response.IsSuccessStatusCode, $"{(int)response.StatusCode} {body}");
        return body.Length == 0 ? default : JsonDocument.Parse(body).RootElement.Clone();
    }
}

public static class Lines
{
    /// <summary>Lines of a quote or invoice as "Description=amount".</summary>
    public static string[] Of(JsonElement priced) => priced.GetProperty("lines").EnumerateArray()
        .Select(l => l.GetProperty("description").GetString() + "=" + Number(l.GetProperty("amount"))).ToArray();

    public static string Totals(JsonElement priced) =>
        $"{Number(priced.GetProperty("net"))} + {Number(priced.GetProperty("tax"))} = {Number(priced.GetProperty("total"))}";

    public static string Number(JsonElement value) =>
        value.GetDecimal().ToString("0.####", CultureInfo.InvariantCulture);
}
