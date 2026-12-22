using Microsoft.EntityFrameworkCore;
using Quillfern.Domain.Exceptions;
using Quillfern.Services.Data;

namespace Quillfern.Services.Catalogue;

public sealed record DepotDto(string Code, string Name, string TimeZoneId, string Currency, int EquipmentCount);

public interface IDepotService
{
    Task<IReadOnlyList<DepotDto>> GetAllAsync(CancellationToken cancellationToken);
    Task<DepotDto> GetAsync(string code, CancellationToken cancellationToken);
}

public sealed class DepotService(QuillfernDbContext db) : IDepotService
{
    public async Task<IReadOnlyList<DepotDto>> GetAllAsync(CancellationToken cancellationToken) =>
        await Query().ToListAsync(cancellationToken);

    public async Task<DepotDto> GetAsync(string code, CancellationToken cancellationToken)
    {
        var depots = await Query().ToListAsync(cancellationToken);
        return depots.SingleOrDefault(d => d.Code == code) ?? throw new NotFoundException("Depot", code);
    }

    private IQueryable<DepotDto> Query() => db.Depots
        .OrderBy(d => d.Code)
        .Select(d => new DepotDto(
            d.Code, d.Name, d.TimeZoneId, d.Currency, db.Equipment.Count(e => e.DepotId == d.Id)));
}
