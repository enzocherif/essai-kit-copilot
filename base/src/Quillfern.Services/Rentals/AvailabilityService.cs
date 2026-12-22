using Microsoft.EntityFrameworkCore;
using Quillfern.Domain.Entities;
using Quillfern.Domain.Exceptions;
using Quillfern.Services.Catalogue;
using Quillfern.Services.Data;

namespace Quillfern.Services.Rentals;

public interface IAvailabilityService
{
    Task<AvailabilityDto> GetAsync(int equipmentId, DateOnly from, DateOnly to, CancellationToken cancellationToken);
}

public sealed class AvailabilityService(QuillfernDbContext db) : IAvailabilityService
{
    public async Task<AvailabilityDto> GetAsync(int equipmentId, DateOnly from, DateOnly to, CancellationToken cancellationToken)
    {
        if (to < from)
        {
            throw new InvalidRequestException("The period ends before it starts.");
        }

        var owned = await db.Equipment
            .Where(e => e.Id == equipmentId)
            .Select(e => (int?)e.UnitsOwned)
            .SingleOrDefaultAsync(cancellationToken)
            ?? throw new NotFoundException("Equipment", equipmentId);

        var taken = await db.Rentals
            .Where(r => r.EquipmentId == equipmentId
                && (r.Status == RentalStatus.Reserved || r.Status == RentalStatus.Out)
                && r.StartDate <= to && r.EndDate >= from)
            .Select(r => new { r.StartDate, r.EndDate, r.Quantity })
            .ToListAsync(cancellationToken);

        var free = owned;
        for (var day = from; day <= to; day = day.AddDays(1))
        {
            free = Math.Min(free, owned - taken.Where(t => t.StartDate <= day && t.EndDate >= day).Sum(t => t.Quantity));
        }

        return new AvailabilityDto(equipmentId, from, to, Math.Max(0, free));
    }
}
