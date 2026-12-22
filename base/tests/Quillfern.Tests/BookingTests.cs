using System.Net;
using System.Net.Http.Json;
using Quillfern.Services.Catalogue;
using Quillfern.Services.Rentals;
using Quillfern.Tests.Support;

namespace Quillfern.Tests;

public sealed class BookingTests : IDisposable
{
    private readonly ApiFactory _api = new();

    public void Dispose() => _api.Dispose();

    [Fact]
    public async Task Booking_takes_stock_and_deposit()
    {
        var washer = await _api.AddEquipmentAsync(rate: 40m, units: 2);
        var rental = await _api.BookAsync(washer, await _api.AddCustomerAsync());

        Assert.Equal(80m, rental.DepositAmount);
        Assert.Equal([80m], _api.Deposits.Held.Values);
        var free = await _api.BackOffice().GetFromJsonAsync<AvailabilityDto>(
            $"/api/equipment/{washer.Id}/availability?from=2024-05-08&to=2024-05-10");
        Assert.Equal(1, free!.UnitsFree);
    }

    [Fact]
    public async Task Booking_more_than_the_stock_is_refused()
    {
        var washer = await _api.AddEquipmentAsync(units: 1);
        var customer = await _api.AddCustomerAsync();
        await _api.BookAsync(washer, customer);

        var response = await _api.BackOffice().PostAsJsonAsync("/api/rentals", new BookRentalRequest(
            customer.Id, washer.Id, 1, new DateOnly(2024, 5, 8), new DateOnly(2024, 5, 9)));

        Assert.Equal(HttpStatusCode.Conflict, response.StatusCode);
        Assert.Single(_api.Deposits.Held);
    }

    [Fact]
    public async Task Refused_card_is_a_402()
    {
        var washer = await _api.AddEquipmentAsync();
        var customer = await _api.AddCustomerAsync();
        _api.Deposits.Declines = true;

        var response = await _api.BackOffice().PostAsJsonAsync("/api/rentals", new BookRentalRequest(
            customer.Id, washer.Id, 1, new DateOnly(2024, 5, 8), new DateOnly(2024, 5, 9)));

        Assert.Equal(HttpStatusCode.PaymentRequired, response.StatusCode);
    }

    [Fact]
    public async Task Cancelling_frees_stock_and_deposit()
    {
        var washer = await _api.AddEquipmentAsync(units: 1);
        var customer = await _api.AddCustomerAsync();
        var rental = await _api.BookAsync(washer, customer);

        await _api.PostAsync($"/api/rentals/{rental.Id}/cancel");

        Assert.Empty(_api.Deposits.Held);
        await _api.BookAsync(washer, customer);
    }

    [Fact]
    public async Task A_rental_out_cannot_be_cancelled()
    {
        var rental = await _api.BookAsync(await _api.AddEquipmentAsync(), await _api.AddCustomerAsync());
        await _api.PostAsync($"/api/rentals/{rental.Id}/pickup");

        var response = await _api.BackOffice().PostAsync($"/api/rentals/{rental.Id}/cancel", null);

        Assert.Equal(HttpStatusCode.Conflict, response.StatusCode);
    }
}
