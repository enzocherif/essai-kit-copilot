using System.Net;
using System.Net.Http.Json;
using Quillfern.Services.Rentals;
using Quillfern.Tests.Support;

namespace Quillfern.Tests;

public sealed class AccessTests : IDisposable
{
    private readonly ApiFactory _api = new();

    public void Dispose() => _api.Dispose();

    [Fact]
    public async Task Pickup_depot_sees_and_handles_its_rental()
    {
        var rental = await _api.BookAsync(await _api.AddEquipmentAsync("BLD"), await _api.AddCustomerAsync());
        var clerk = _api.As("clerk", "BLD");

        Assert.Equal(HttpStatusCode.OK, (await clerk.GetAsync($"/api/rentals/{rental.Id}")).StatusCode);
        Assert.Single((await clerk.GetFromJsonAsync<List<RentalDto>>("/api/rentals", ApiFactory.Json))!);
        Assert.Equal(HttpStatusCode.OK, (await clerk.PostAsync($"/api/rentals/{rental.Id}/pickup", null)).StatusCode);
    }

    [Fact]
    public async Task Statements_are_for_the_back_office()
    {
        var customer = await _api.AddCustomerAsync();
        var response = await _api.As("manager", "BLD").GetAsync($"/api/customers/{customer.Id}/statement?month=2024-05");
        Assert.Equal(HttpStatusCode.Forbidden, response.StatusCode);
    }

    [Fact]
    public async Task Closing_report_is_for_the_depot()
    {
        var response = await _api.As("clerk", "LIS").GetAsync("/api/depots/BLD/closing-report?date=2024-05-06");
        Assert.Equal(HttpStatusCode.Forbidden, response.StatusCode);
    }
}
