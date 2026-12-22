using System.Net.Http.Json;
using Quillfern.Services.Billing;
using Quillfern.Tests.Support;

namespace Quillfern.Tests;

public sealed class BillingTests : IDisposable
{
    private readonly ApiFactory _api = new();

    public void Dispose() => _api.Dispose();

    [Fact]
    public async Task Quote_lists_hire_and_waiver()
    {
        var washer = await _api.AddEquipmentAsync("LIS", rate: 50m);
        var response = await _api.As("clerk", "LIS").PostAsJsonAsync("/api/quotes",
            new QuoteRequest(washer.Id, 2, new DateOnly(2024, 5, 6), new DateOnly(2024, 5, 8), true));

        var quote = await response.Content.ReadFromJsonAsync<QuoteDto>();
        Assert.Equal([new PriceLineDto("Hire", 300m), new PriceLineDto("Damage waiver", 24m)], quote!.Lines);
        Assert.Equal((324m, 74.52m, 398.52m), (quote.Net, quote.Tax, quote.Total));
    }

    [Fact]
    public async Task Late_return_is_charged()
    {
        var washer = await _api.AddEquipmentAsync("BLD", rate: 40m);
        var customer = await _api.AddCustomerAsync();
        var rental = await _api.BookAsync(washer, customer);
        await _api.PostAsync($"/api/rentals/{rental.Id}/pickup");
        _api.Clock.Now = new DateTimeOffset(2024, 5, 10, 17, 0, 0, TimeSpan.Zero);
        await _api.PostAsync($"/api/rentals/{rental.Id}/return");

        var response = await _api.BackOffice().PostAsync($"/api/rentals/{rental.Id}/invoice", null);

        var invoice = await response.Content.ReadFromJsonAsync<InvoiceDto>();
        Assert.Equal([new PriceLineDto("Hire", 120m), new PriceLineDto("Late return", 100m)], invoice!.Lines);
        Assert.Equal(230.45m, invoice.Total);
    }

    [Fact]
    public async Task Statement_covers_the_month()
    {
        var washer = await _api.AddEquipmentAsync("LIS", rate: 50m);
        var customer = await _api.AddCustomerAsync();
        await _api.BookAsync(washer, customer, "2024-05-31", "2024-06-01");
        await _api.BookAsync(washer, customer, "2024-06-03", "2024-06-03");

        var statement = await _api.BackOffice().GetFromJsonAsync<StatementDto>(
            $"/api/customers/{customer.Id}/statement?month=2024-05");

        var entry = Assert.Single(statement!.Entries);
        Assert.True(entry.Estimated);
        Assert.Equal((2, 123m), (entry.Days, entry.Total));
    }
}
