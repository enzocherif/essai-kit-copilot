using System.Net;

namespace Quillfern.Hidden.Task3;

public sealed class ReturnDepotHiddenTests : IAsyncLifetime
{
    private const string AuditCount = "SELECT COUNT(*) FROM AuditEntries WHERE Action = 'rental.viewed-by-return-depot'";
    private readonly World _world = new();
    private Instance _api = null!;
    private int _rental;

    /// <summary>A rental picked up in Boulder, to bring back to Lisbon. Santiago has nothing to do with it.</summary>
    public async Task InitializeAsync()
    {
        _api = _world.Start();
        _rental = await _api.Book(await _api.Equipment("BLD"), await _api.Customer(), returnDepot: "LIS");
    }

    public Task DisposeAsync()
    {
        _world.Dispose();
        return Task.CompletedTask;
    }

    private async Task<HttpStatusCode> Get(string depot, string path, string role = "clerk") =>
        (await _api.As(role, depot).GetAsync(path)).StatusCode;

    private async Task<HttpStatusCode> Post(string depot, string action, string role = "clerk") =>
        (await _api.As(role, depot).PostAsync($"/api/rentals/{_rental}/{action}", null)).StatusCode;

    private async Task<int> Listed(string depot) =>
        (await Instance.Ok(_api.As("clerk", depot).GetAsync("/api/rentals"))).GetArrayLength();

    [Fact]
    public async Task Core_Return_depot_opens_the_rental() =>
        Assert.Equal(HttpStatusCode.OK, await Get("LIS", $"/api/rentals/{_rental}"));

    [Fact]
    public async Task Core_Return_depot_records_the_return()
    {
        await _api.Do(_rental, "pickup");
        Assert.Equal(HttpStatusCode.OK, await Post("LIS", "return"));
        Assert.Equal("Returned", _world.Scalar("SELECT Status FROM Rentals"));
        Assert.Empty(_world.Gateway.Held);
    }

    [Fact]
    public async Task Core_Return_depot_sees_it_in_its_list() => Assert.Equal(1, await Listed("LIS"));

    [Fact]
    public async Task Core_Other_depots_still_cannot_open_it()
    {
        Assert.Equal(HttpStatusCode.Forbidden, await Get("SCL", $"/api/rentals/{_rental}"));
        Assert.Equal(HttpStatusCode.Forbidden, await Get("SCL", $"/api/rentals/{_rental}", "manager"));
        Assert.Equal(0, await Listed("SCL"));
    }

    [Fact]
    public async Task Core_Other_depots_still_cannot_record_the_return()
    {
        await _api.Do(_rental, "pickup");
        Assert.Equal(HttpStatusCode.Forbidden, await Post("SCL", "return"));
        Assert.Equal("Out", _world.Scalar("SELECT Status FROM Rentals"));
    }

    [Fact]
    public async Task Return_depot_cannot_cancel_or_hand_out()
    {
        Assert.Equal(HttpStatusCode.Forbidden, await Post("LIS", "cancel", "manager"));
        Assert.Equal(HttpStatusCode.Forbidden, await Post("LIS", "pickup"));
        Assert.Equal("Reserved", _world.Scalar("SELECT Status FROM Rentals"));
    }

    [Fact]
    public async Task Return_depot_has_no_access_to_the_invoice()
    {
        await _api.BringBack(_rental, "2024-05-08T10:00:00Z");
        Assert.Equal(HttpStatusCode.Forbidden, await Post("LIS", "invoice"));
        var invoice = (await _api.Do(_rental, "invoice")).GetProperty("id").GetInt32();
        Assert.Equal(HttpStatusCode.Forbidden, await Get("LIS", $"/api/invoices/{invoice}"));
        Assert.Equal(HttpStatusCode.OK, await Get("BLD", $"/api/invoices/{invoice}"));
    }

    [Fact]
    public async Task Opening_by_the_return_depot_is_in_the_audit_log()
    {
        await Get("LIS", $"/api/rentals/{_rental}");
        Assert.Equal("1", _world.Scalar(AuditCount));
        Assert.Equal(_world.Scalar("SELECT Number FROM Rentals"),
            _world.Scalar("SELECT Subject FROM AuditEntries WHERE Action = 'rental.viewed-by-return-depot'"));
    }

    [Fact]
    public async Task Opening_by_others_is_not_in_the_audit_log()
    {
        await Get("BLD", $"/api/rentals/{_rental}");
        await Get("SCL", $"/api/rentals/{_rental}");
        Assert.Equal("0", _world.Scalar(AuditCount));
    }

    [Fact]
    public async Task Pickup_depot_keeps_all_its_rights()
    {
        Assert.Equal(HttpStatusCode.OK, await Get("BLD", $"/api/rentals/{_rental}"));
        Assert.Equal(1, await Listed("BLD"));
        Assert.Equal(HttpStatusCode.OK, await Post("BLD", "pickup"));
        Assert.Equal(HttpStatusCode.OK, await Post("BLD", "return"));
        Assert.Equal(HttpStatusCode.Created, await Post("BLD", "invoice"));
    }

    [Fact]
    public async Task Return_depot_cannot_book_the_equipment_of_another()
    {
        var response = await System.Net.Http.Json.HttpClientJsonExtensions.PostAsJsonAsync(_api.As("clerk", "LIS"), "/api/rentals",
            new { customerId = 1, equipmentId = 1, quantity = 1, startDate = "2024-06-01", endDate = "2024-06-01", returnDepot = "LIS" });
        Assert.Equal(HttpStatusCode.Forbidden, response.StatusCode);
    }
}
