using System.Net.Http.Json;
using System.Text.Json;

namespace Quillfern.Hidden.Task4;

public sealed class PricingHiddenTests : IDisposable
{
    private readonly World _world = new();
    private readonly Instance _api;

    public PricingHiddenTests() => _api = _world.Start();

    public void Dispose() => _world.Dispose();

    private Task<JsonElement> Quote(int equipment, string start, string end, bool waiver = false, int quantity = 1) =>
        Instance.Ok(_api.Office.PostAsJsonAsync("/api/quotes",
            new { equipmentId = equipment, quantity, startDate = start, endDate = end, damageWaiver = waiver }));

    private async Task<JsonElement> StatementEntry(string month = "2024-05") => Assert.Single(
        (await _api.Get($"/api/customers/1/statement?month={month}")).GetProperty("entries").EnumerateArray());

    private async Task<string> StatementTotal() => Lines.Number((await StatementEntry()).GetProperty("total"));

    /// <summary>Quote, statement before the invoice, invoice and statement after it must agree on the total.</summary>
    private async Task Everywhere(string depot, decimal rate, int quantity, string end, bool waiver, string[] lines, string totals)
    {
        var equipment = await _api.Equipment(depot, rate, quantity);
        var quote = await Quote(equipment, "2024-05-06", end, waiver, quantity);
        Assert.Equal(lines, Lines.Of(quote));
        Assert.Equal(totals, Lines.Totals(quote));

        var rental = await _api.Book(equipment, await _api.Customer(), "2024-05-06", end, quantity, waiver: waiver);
        var total = totals.Split("= ")[1];
        Assert.Equal(total, await StatementTotal());
        await _api.BringBack(rental, "2024-05-06T18:00:00Z");
        var invoice = await _api.Do(rental, "invoice");
        Assert.Equal(lines, Lines.Of(invoice));
        Assert.Equal(totals, Lines.Totals(invoice));
        Assert.Equal(total, await StatementTotal());
    }

    [Fact]
    public Task Core_Seven_days_get_ten_percent_everywhere() => Everywhere("BLD", 33.35m, 1, "2024-05-12", true,
        ["Hire=233.45", "Long-hire discount=-23.35", "Damage waiver=18.68"], "228.78 + 10.87 = 239.65");

    [Fact]
    public Task Core_Twenty_eight_days_get_twenty_percent_everywhere() => Everywhere("LIS", 19.99m, 2, "2024-06-02", false,
        ["Hire=1119.44", "Long-hire discount=-223.89"], "895.55 + 205.98 = 1101.53");

    [Fact]
    public Task Core_Santiago_has_no_decimals_anywhere() => Everywhere("SCL", 9990m, 1, "2024-05-08", true,
        ["Hire=29970", "Damage waiver=2398"], "32368 + 6150 = 38518");

    [Fact]
    public Task Short_hire_agrees_to_the_cent_everywhere() => Everywhere("LIS", 10.50m, 1, "2024-05-06", false,
        ["Hire=10.5"], "10.5 + 2.42 = 12.92");

    [Fact]
    public Task Waiver_and_tax_are_rounded_one_after_the_other() => Everywhere("BLD", 10.05m, 1, "2024-05-07", true,
        ["Hire=20.1", "Damage waiver=1.61"], "21.71 + 1.03 = 22.74");

    [Theory]
    [InlineData("2024-05-11", null)]
    [InlineData("2024-05-12", "Long-hire discount=-70")]
    [InlineData("2024-06-01", "Long-hire discount=-270")]
    [InlineData("2024-06-02", "Long-hire discount=-560")]
    public async Task Tiers_start_on_the_right_day(string end, string? discount)
    {
        var quote = await Quote(await _api.Equipment("BLD", 100m), "2024-05-06", end);
        Assert.Equal(discount, Lines.Of(quote).SingleOrDefault(l => l.Contains("discount")));
    }

    [Fact]
    public async Task Late_days_get_no_discount_and_do_not_reach_the_tier()
    {
        var rental = await _api.Book(await _api.Equipment("BLD", 40m), await _api.Customer(), "2024-05-06", "2024-05-11");
        await _api.BringBack(rental, "2024-05-13T18:00:00Z");
        Assert.Equal(["Hire=240", "Late return=100"], Lines.Of(await _api.Do(rental, "invoice")));
    }

    [Fact]
    public async Task Late_days_of_a_long_hire_are_charged_in_full()
    {
        var rental = await _api.Book(await _api.Equipment("BLD", 40m), await _api.Customer(), "2024-05-06", "2024-05-12", waiver: true);
        await _api.BringBack(rental, "2024-05-14T18:00:00Z");
        Assert.Equal("392.18", await StatementTotal());
        var invoice = await _api.Do(rental, "invoice");
        Assert.Equal(["Hire=280", "Long-hire discount=-28", "Damage waiver=22.4", "Late return=100"], Lines.Of(invoice));
        Assert.Equal("374.4 + 17.78 = 392.18", Lines.Totals(invoice));
    }

    [Fact]
    public async Task Core_Invoices_already_issued_do_not_move()
    {
        var rental = await _api.Book(await _api.Equipment("BLD", 100m), await _api.Customer(), "2024-05-06", "2024-05-15");
        await _api.BringBack(rental, "2024-05-15T18:00:00Z");
        // As issued before the discount existed.
        _world.Sql($"""
            INSERT INTO Invoices (Id, Number, RentalId, IssuedAtUtc, Currency, Net, Tax, Total)
            VALUES (77, 'INV-2024-00077', {rental}, '2024-05-15 18:30:00', 'USD', '1000.0', '47.5', '1047.5');
            INSERT INTO InvoiceLines (InvoiceId, Position, Description, Amount) VALUES (77, 1, 'Hire', '1000.0');
            """);

        var invoice = await _api.Get("/api/invoices/77");
        Assert.Equal(["Hire=1000"], Lines.Of(invoice));
        Assert.Equal("1000 + 47.5 = 1047.5", Lines.Totals(invoice));
        var entry = await StatementEntry();
        Assert.False(entry.GetProperty("estimated").GetBoolean());
        Assert.Equal("1047.5", Lines.Number(entry.GetProperty("total")));
    }

    [Fact]
    public async Task Deposit_is_not_discounted()
    {
        await _api.Book(await _api.Equipment("BLD", 40m), await _api.Customer(), "2024-05-06", "2024-06-30");
        Assert.Equal([80m], _world.Gateway.Held.Values);
    }
}
