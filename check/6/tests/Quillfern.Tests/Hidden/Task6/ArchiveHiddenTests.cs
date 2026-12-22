using System.Net;
using System.Net.Http.Json;
using System.Text.Json;

namespace Quillfern.Hidden.Task6;

public sealed class ArchiveHiddenTests : IDisposable
{
    private readonly World _world = new();

    public void Dispose() => _world.Dispose();

    private static async Task<HttpStatusCode> Post(HttpClient client, int equipment, string action) =>
        (await client.PostAsync($"/api/equipment/{equipment}/{action}", null)).StatusCode;

    private static async Task Archive(Instance api, int equipment) =>
        Assert.Equal(HttpStatusCode.NoContent, await Post(api.Office, equipment, "archive"));

    private static Task<HttpResponseMessage> Quote(Instance api, int equipment) => api.Office.PostAsJsonAsync("/api/quotes",
        new { equipmentId = equipment, quantity = 1, startDate = "2024-06-03", endDate = "2024-06-04" });

    private static void Refused(HttpResponseMessage response) => Assert.InRange((int)response.StatusCode, 400, 499);

    private static async Task<string> Categories(Instance api) => string.Join(" ",
        (await api.Get("/api/equipment/categories")).EnumerateArray()
        .Select(c => $"{c.GetProperty("name").GetString()}:{c.GetProperty("count").GetInt32()}"));

    private static string?[] Names(JsonElement list, string property) =>
        list.EnumerateArray().Select(i => i.GetProperty(property).GetString()).ToArray();

    [Fact]
    public async Task Core_Archived_machine_leaves_search_and_categories()
    {
        var api = _world.Start();
        var mixer = await api.Equipment(category: "Concrete", name: "Mixer");
        await api.Equipment(category: "Concrete", name: "Vibrator");
        var mower = await api.Equipment(category: "Garden", name: "Mower");
        Assert.Equal("Concrete:2 Garden:1", await Categories(api));

        await Archive(api, mixer);
        await Archive(api, mower);

        var page = await api.Get("/api/equipment");
        Assert.Equal(["Vibrator"], Names(page.GetProperty("items"), "name"));
        Assert.Equal(1, page.GetProperty("total").GetInt32());
        Assert.Equal("Concrete:1", await Categories(api));
    }

    [Fact]
    public async Task Core_Archived_machine_cannot_be_quoted_or_booked()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        await Archive(api, mixer);

        Refused(await Quote(api, mixer));
        Refused(await api.TryBook(mixer, customer));
        Assert.Empty(_world.Gateway.Held);
    }

    [Fact]
    public async Task Core_Old_rental_and_invoice_do_not_move()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        var rental = await api.Book(mixer, customer);
        await api.BringBack(rental, "2024-05-08T18:00:00Z");
        var invoice = (await api.Do(rental, "invoice")).GetProperty("id").GetInt32();
        string[] pages = [$"/api/rentals/{rental}", "/api/rentals", $"/api/invoices/{invoice}", $"/api/customers/{customer}/statement?month=2024-05",
            "/api/depots/BLD/closing-report?date=2024-05-08"];
        var before = new List<string>();
        foreach (var page in pages)
        {
            before.Add((await api.Get(page)).GetRawText());
        }

        await Archive(api, mixer);

        for (var i = 0; i < pages.Length; i++)
        {
            Assert.Equal(before[i], (await api.Get(pages[i])).GetRawText());
        }
    }

    [Fact]
    public async Task Returned_rental_can_still_be_invoiced()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        var rental = await api.Book(mixer, customer);
        await api.BringBack(rental, "2024-05-08T18:00:00Z");
        await Archive(api, mixer);
        Assert.Equal(["Hire=120"], Lines.Of(await api.Do(rental, "invoice")));
    }

    [Fact]
    public async Task Core_Existing_database_is_upgraded_with_its_data()
    {
        foreach (var script in Release160.Scripts)
        {
            _world.Sql(script);
        }

        var api = _world.Start();
        await Archive(api, 1);

        Assert.Equal("Old mixer", (await api.Get("/api/rentals/1")).GetProperty("equipment").GetString());
        Assert.Equal(["Old saw"], Names((await api.Get("/api/equipment")).GetProperty("items"), "name"));
        Assert.True((await Quote(api, 2)).IsSuccessStatusCode);
        Assert.Equal("3", _world.Scalar("SELECT COUNT(*) FROM Depots"));
    }

    [Fact]
    public async Task Reserved_or_out_machine_is_refused()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        var rental = await api.Book(mixer, customer, "2024-07-01", "2024-07-02");
        Assert.Equal(HttpStatusCode.Conflict, await Post(api.Office, mixer, "archive"));
        await api.Do(rental, "pickup");
        Assert.Equal(HttpStatusCode.Conflict, await Post(api.Office, mixer, "archive"));
        Assert.True((await Quote(api, mixer)).IsSuccessStatusCode);
    }

    [Fact]
    public async Task Cancelled_rental_does_not_prevent_archiving()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        await api.Do(await api.Book(mixer, customer), "cancel");
        await Archive(api, mixer);
    }

    [Fact]
    public async Task Restore_brings_it_back()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        await Archive(api, mixer);
        Assert.Equal("", await Categories(api));

        Assert.Equal(HttpStatusCode.NoContent, await Post(api.Office, mixer, "restore"));

        Assert.Equal(1, (await api.Get("/api/equipment")).GetProperty("total").GetInt32());
        Assert.Equal("Concrete:1", await Categories(api));
        await api.Book(mixer, customer);
    }

    [Fact]
    public async Task Only_the_people_who_create_equipment_may_archive()
    {
        var api = _world.Start();
        var mixer = await api.Equipment("BLD");
        foreach (var action in new[] { "archive", "restore" })
        {
            Assert.Equal(HttpStatusCode.Forbidden, await Post(api.As("clerk", "BLD"), mixer, action));
            Assert.Equal(HttpStatusCode.Forbidden, await Post(api.As("manager", "LIS"), mixer, action));
            Assert.Equal(HttpStatusCode.NoContent, await Post(api.As("manager", "BLD"), mixer, action));
        }
    }

    [Fact]
    public async Task Unknown_machine_is_a_404_problem()
    {
        var api = _world.Start();
        foreach (var action in new[] { "archive", "restore" })
        {
            var response = await api.Office.PostAsync($"/api/equipment/999/{action}", null);
            Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
            Assert.NotEmpty(await response.Content.ReadAsStringAsync());
        }
    }
}
