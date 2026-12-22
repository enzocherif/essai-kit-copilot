using Microsoft.AspNetCore.Mvc;
using Quillfern.Api.Auth;
using Quillfern.Services.Catalogue;
using Quillfern.Services.Rentals;

namespace Quillfern.Api.Controllers;

[ApiController]
[Route("api/equipment")]
public sealed class EquipmentController(IEquipmentService equipment, IAvailabilityService availability) : ControllerBase
{
    [HttpGet]
    public Task<PageDto<EquipmentDto>> Search(
        string? depot, string? category, string? text, CancellationToken cancellationToken, int page = 1, int pageSize = 20) =>
        equipment.SearchAsync(depot, category, text, page, pageSize, cancellationToken);

    [HttpGet("categories")]
    public Task<IReadOnlyList<CategoryDto>> Categories(CancellationToken cancellationToken) =>
        equipment.GetCategoriesAsync(cancellationToken);

    [HttpGet("{id:int}")]
    public Task<EquipmentDto> Get(int id, CancellationToken cancellationToken) => equipment.GetAsync(id, cancellationToken);

    [HttpGet("{id:int}/availability")]
    public Task<AvailabilityDto> Availability(
        int id, [FromQuery] DateOnly from, [FromQuery] DateOnly to, CancellationToken cancellationToken) =>
        availability.GetAsync(id, from, to, cancellationToken);

    [HttpPost]
    public async Task<ActionResult<EquipmentDto>> Create(CreateEquipmentRequest request, CancellationToken cancellationToken)
    {
        var created = await equipment.CreateAsync(request, User.ToStaff(), cancellationToken);
        return CreatedAtAction(nameof(Get), new { id = created.Id }, created);
    }
}
