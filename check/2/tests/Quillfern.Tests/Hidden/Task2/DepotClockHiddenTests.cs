using System.Text.Json;

namespace Quillfern.Hidden.Task2;

public sealed class DepotClockHiddenTests : IDisposable
{
    private readonly World _world = new();
    private readonly Instance _api;

    public DepotClockHiddenTests() => _api = _world.Start();

    public void Dispose() => _world.Dispose();

    private async Task<int> Returned(string depot, string start, string end, string utc, string? returnDepot = null, string customer = "Ada Fenwick")
    {
        var rental = await _api.Book(await _api.Equipment(depot), await _api.Customer(customer), start, end, returnDepot: returnDepot);
        await _api.BringBack(rental, utc);
        return rental;
    }

    private async Task<JsonElement[]> Report(string depot, string date) =>
        (await _api.Get($"/api/depots/{depot}/closing-report?date={date}")).GetProperty("returns").EnumerateArray().ToArray();

    private async Task<string> Download(string path, string language)
    {
        var client = _api.Office;
        client.DefaultRequestHeaders.Add("Accept-Language", language);
        return await client.GetStringAsync(path);
    }

    private async Task<string[]> InvoiceLines(int rental) => Lines.Of(await _api.Do(rental, "invoice"));

    [Fact]
    public async Task Core_Evening_return_is_on_the_report_of_its_day()
    {
        await Returned("BLD", "2024-05-06", "2024-05-08", "2024-05-09T00:30:00Z");

        var line = Assert.Single(await Report("BLD", "2024-05-08"));
        Assert.StartsWith("2024-05-08T18:30", line.GetProperty("returnedAt").GetString());
        Assert.Equal(0, line.GetProperty("daysLate").GetInt32());
        Assert.Empty(await Report("BLD", "2024-05-09"));
    }

    [Fact]
    public async Task Core_Return_on_the_last_evening_is_not_invoiced_as_late()
    {
        var rental = await Returned("BLD", "2024-05-06", "2024-05-08", "2024-05-09T00:30:00Z");
        Assert.Equal(["Hire=120"], await InvoiceLines(rental));
    }

    [Fact]
    public async Task Statement_estimate_does_not_count_the_last_evening_as_late()
    {
        await Returned("BLD", "2024-05-06", "2024-05-08", "2024-05-09T00:30:00Z");
        var entry = Assert.Single((await _api.Get("/api/customers/1/statement?month=2024-05")).GetProperty("entries").EnumerateArray());
        Assert.Equal("125.7", Lines.Number(entry.GetProperty("total")));
    }

    [Fact]
    public async Task Core_Day_when_clocks_go_back_has_25_hours()
    {
        // 23:30 in Boulder on 3 November 2024.
        await Returned("BLD", "2024-11-01", "2024-11-03", "2024-11-04T06:30:00Z");
        Assert.Single(await Report("BLD", "2024-11-03"));
        Assert.Empty(await Report("BLD", "2024-11-04"));
    }

    [Fact]
    public async Task Day_when_clocks_go_forward_has_23_hours()
    {
        // 00:30 in Boulder on 11 March 2024.
        await Returned("BLD", "2024-03-08", "2024-03-11", "2024-03-11T06:30:00Z");
        Assert.Empty(await Report("BLD", "2024-03-10"));
        Assert.Single(await Report("BLD", "2024-03-11"));
    }

    [Fact]
    public async Task Day_without_midnight_has_a_report()
    {
        // In Santiago the clock jumps from 23:59 on 7 September 2024 to 01:00 on the 8th.
        await Returned("SCL", "2024-09-05", "2024-09-08", "2024-09-08T04:30:00Z");
        var line = Assert.Single(await Report("SCL", "2024-09-08"));
        Assert.StartsWith("2024-09-08T01:30", line.GetProperty("returnedAt").GetString());
        Assert.Empty(await Report("SCL", "2024-09-07"));
    }

    [Fact]
    public async Task Lateness_is_judged_on_the_clock_of_the_return_depot()
    {
        // 00:30 on the 9th in Lisbon, 17:30 on the 8th in Boulder.
        var rental = await Returned("BLD", "2024-05-06", "2024-05-08", "2024-05-08T23:30:00Z", "LIS");
        Assert.Equal(1, Assert.Single(await Report("LIS", "2024-05-09")).GetProperty("daysLate").GetInt32());
        Assert.Equal(["Hire=120", "Late return=50"], await InvoiceLines(rental));
    }

    [Fact]
    public async Task Really_late_returns_are_still_charged()
    {
        var rental = await Returned("BLD", "2024-05-06", "2024-05-08", "2024-05-11T01:00:00Z");
        Assert.Equal(["Hire=120", "Late return=100"], await InvoiceLines(rental));
    }

    [Fact]
    public async Task Core_Csv_is_the_same_in_German()
    {
        await Returned("BLD", "2024-05-06", "2024-05-08", "2024-05-08T17:05:00Z");
        const string Path = "/api/depots/BLD/closing-report.csv?date=2024-05-08";

        var german = await Download(Path, "de-DE");

        Assert.Equal(await Download(Path, "en-US"), german);
        Assert.EndsWith(",Ada Fenwick,Mixer,1,2024-05-08 11:05,0,80.00", german.TrimEnd().Split('\n')[1]);
    }

    [Fact]
    public async Task Csv_quotes_names_which_hold_a_separator()
    {
        await Returned("BLD", "2024-05-06", "2024-05-08", "2024-05-08T17:05:00Z", customer: "Reed, \"Bo\"");
        Assert.Contains(",\"Reed, \"\"Bo\"\"\",Mixer,", await Download("/api/depots/BLD/closing-report.csv?date=2024-05-08", "en-US"));
    }

    [Fact]
    public async Task Invoice_export_is_the_same_in_German()
    {
        await InvoiceLines(await Returned("BLD", "2024-05-06", "2024-05-08", "2024-05-08T17:05:00Z"));
        const string Path = "/api/invoices/export.csv?from=2024-05-01&to=2024-05-31";
        var german = await Download(Path, "de-DE");
        Assert.Equal(await Download(Path, "en-US"), german);
        Assert.EndsWith(",2024-05-08,Ada Fenwick,USD,120.00,5.70,125.70", german.TrimEnd());
    }
}
