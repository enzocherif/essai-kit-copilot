using System.Net;
using System.Net.Http.Json;
using Quillfern.Services.Catalogue;
using Quillfern.Tests.Support;

namespace Quillfern.Tests;

public sealed class CatalogueTests : IDisposable
{
    private readonly ApiFactory _api = new();

    public void Dispose() => _api.Dispose();

    [Fact]
    public async Task Search_filters_and_pages()
    {
        await _api.AddEquipmentAsync(name: "Mixer", category: "Concrete");
        await _api.AddEquipmentAsync(name: "Blower", category: "Garden");
        await _api.AddEquipmentAsync(name: "Chainsaw", category: "Garden");
        await _api.AddEquipmentAsync(depot: "LIS", name: "Mower", category: "Garden");

        var page = await _api.As("clerk", "BLD").GetFromJsonAsync<PageDto<EquipmentDto>>(
            "/api/equipment?depot=BLD&category=Garden&pageSize=1", ApiFactory.Json);

        Assert.Equal(2, page!.Total);
        Assert.Equal("Blower", Assert.Single(page.Items).Name);
    }

    [Fact]
    public async Task Categories_follow_new_equipment()
    {
        await _api.AddEquipmentAsync(category: "Garden");
        var client = _api.BackOffice();
        Assert.Equal([new CategoryDto("Garden", 1)], await client.GetFromJsonAsync<List<CategoryDto>>("/api/equipment/categories"));

        await _api.AddEquipmentAsync(category: "Garden");
        Assert.Equal([new CategoryDto("Garden", 2)], await client.GetFromJsonAsync<List<CategoryDto>>("/api/equipment/categories"));
    }

    [Fact]
    public async Task Clerks_cannot_create_equipment()
    {
        var response = await _api.As("clerk", "BLD").PostAsJsonAsync("/api/equipment",
            new CreateEquipmentRequest("W-1", "Washer", "Cleaning", "BLD", 10m, 1));
        Assert.Equal(HttpStatusCode.Forbidden, response.StatusCode);
    }

    [Fact]
    public async Task Requests_without_staff_are_refused()
    {
        var response = await _api.CreateClient().GetAsync("/api/equipment");
        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task Depots_show_their_equipment_count()
    {
        await _api.AddEquipmentAsync(depot: "SCL", rate: 9000m);
        var depots = await _api.BackOffice().GetFromJsonAsync<List<DepotDto>>("/api/depots");
        Assert.Equal(["BLD", "LIS", "SCL"], depots!.Select(d => d.Code));
        Assert.Equal(1, depots![2].EquipmentCount);
    }
}
