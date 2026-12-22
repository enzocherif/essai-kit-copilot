using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Quillfern.Services.Catalogue;
using Quillfern.Services.Customers;
using Quillfern.Services.Deposits;
using Quillfern.Services.Reminders;
using Quillfern.Services.Rentals;

namespace Quillfern.Tests.Support;

/// <summary>The real API on a database of its own, with a clock and outside services under the control of the test.</summary>
public sealed class ApiFactory : WebApplicationFactory<Program>
{
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        Converters = { new JsonStringEnumConverter() }
    };

    private readonly string _file = Path.Combine(Path.GetTempPath(), $"quillfern-{Guid.NewGuid():N}.db");

    public TestClock Clock { get; } = new(new DateTimeOffset(2024, 5, 6, 15, 0, 0, TimeSpan.Zero));
    public RecordingDepositGateway Deposits { get; } = new();
    public RecordingSender Sender { get; } = new();

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseSetting("ConnectionStrings:Main", $"Data Source={_file};Pooling=False");
        builder.UseSetting("Reminders:Enabled", "false");
        builder.ConfigureTestServices(services =>
        {
            services.RemoveAll<TimeProvider>();
            services.AddSingleton<TimeProvider>(Clock);
            services.RemoveAll<IDepositGateway>();
            services.AddSingleton<IDepositGateway>(Deposits);
            services.RemoveAll<INotificationSender>();
            services.AddSingleton<INotificationSender>(Sender);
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

    public HttpClient BackOffice() => As("backoffice");

    public async Task<EquipmentDto> AddEquipmentAsync(
        string depot = "BLD", decimal rate = 40m, int units = 2, string category = "Cleaning", string name = "Pressure washer")
    {
        var response = await BackOffice().PostAsJsonAsync("/api/equipment",
            new CreateEquipmentRequest($"SKU-{Guid.NewGuid():N}", name, category, depot, rate, units));
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<EquipmentDto>(Json))!;
    }

    public async Task<CustomerDto> AddCustomerAsync(string name = "Ada Fenwick", string email = "ada@example.test")
    {
        var response = await BackOffice().PostAsJsonAsync("/api/customers", new SaveCustomerRequest(name, email));
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<CustomerDto>(Json))!;
    }

    public async Task<RentalDto> BookAsync(
        EquipmentDto equipment, CustomerDto customer, string start = "2024-05-06", string end = "2024-05-08",
        int quantity = 1, bool waiver = false)
    {
        var response = await BackOffice().PostAsJsonAsync("/api/rentals", new BookRentalRequest(
            customer.Id, equipment.Id, quantity, DateOnly.Parse(start), DateOnly.Parse(end), null, waiver));
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<RentalDto>(Json))!;
    }

    public async Task PostAsync(string path) =>
        (await BackOffice().PostAsync(path, null)).EnsureSuccessStatusCode();

    protected override void Dispose(bool disposing)
    {
        base.Dispose(disposing);
        File.Delete(_file);
    }
}
