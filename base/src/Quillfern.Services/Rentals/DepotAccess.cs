using Quillfern.Domain.Entities;
using Quillfern.Domain.Exceptions;
using Quillfern.Domain.Staff;

namespace Quillfern.Services.Rentals;

/// <summary>Keeps the rentals of a depot away from the others, see docs/access.md.</summary>
public static class DepotAccess
{
    /// <remarks>The pick-up depot of the rental must be loaded.</remarks>
    public static void EnsureAllowed(StaffMember staff, Rental rental)
    {
        if (!staff.WorksAt(rental.PickupDepot.Code))
        {
            throw new AccessDeniedException($"Rental {rental.Number} belongs to another depot.");
        }
    }
}
