using System.Net.Http.Json;
using Quillfern.Services.Exports;
using Quillfern.Tests.Support;

namespace Quillfern.Tests;

public sealed class ExportTests : IDisposable
{
    private readonly ApiFactory _api = new();

    public void Dispose() => _api.Dispose();

    [Fact]
    public async Task Closing_report_lists_the_returns_of_the_day()
    {
        var rental = await ReturnedRentalAsync();

        var report = await _api.As("clerk", "BLD").GetFromJsonAsync<ClosingReportDto>("/api/depots/BLD/closing-report?date=2024-05-07");

        var line = Assert.Single(report!.Returns);
        Assert.Equal((rental, 0, 80m), (line.RentalNumber, line.DaysLate, line.DepositReleased));
    }

    [Fact]
    public async Task Invoice_export_has_one_line_per_invoice()
    {
        await ReturnedRentalAsync();
        await _api.PostAsync("/api/rentals/1/invoice");

        var csv = await _api.BackOffice().GetStringAsync("/api/invoices/export.csv?from=2024-05-01&to=2024-05-31");

        Assert.Equal(
            "number,issued_on,customer,currency,net,tax,total\nINV-2024-00001,2024-05-07,Ada Fenwick,USD,120.00,5.70,125.70\n",
            csv);
    }

    private async Task<string> ReturnedRentalAsync()
    {
        var rental = await _api.BookAsync(await _api.AddEquipmentAsync(), await _api.AddCustomerAsync());
        await _api.PostAsync($"/api/rentals/{rental.Id}/pickup");
        _api.Clock.Now = new DateTimeOffset(2024, 5, 7, 17, 0, 0, TimeSpan.Zero);
        await _api.PostAsync($"/api/rentals/{rental.Id}/return");
        return rental.Number;
    }
}
