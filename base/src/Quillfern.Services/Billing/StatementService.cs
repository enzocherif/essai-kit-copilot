using System.Globalization;
using Microsoft.EntityFrameworkCore;
using Quillfern.Domain.Entities;
using Quillfern.Domain.Exceptions;
using Quillfern.Domain.Time;
using Quillfern.Services.Data;

namespace Quillfern.Services.Billing;

public interface IStatementService
{
    /// <param name="month">Month as <c>yyyy-MM</c>.</param>
    Task<StatementDto> GetAsync(int customerId, string month, CancellationToken cancellationToken);
}

public sealed class StatementService(QuillfernDbContext db) : IStatementService
{
    public async Task<StatementDto> GetAsync(int customerId, string month, CancellationToken cancellationToken)
    {
        if (!DateOnly.TryParseExact(month + "-01", "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var first))
        {
            throw new InvalidRequestException("The month is written yyyy-MM.");
        }

        if (!await db.Customers.AnyAsync(c => c.Id == customerId, cancellationToken))
        {
            throw new NotFoundException("Customer", customerId);
        }

        var next = first.AddMonths(1);
        var rentals = await db.Rentals.AsNoTracking()
            .Include(r => r.Equipment)
            .Include(r => r.PickupDepot)
            .Where(r => r.CustomerId == customerId && r.Status != RentalStatus.Cancelled
                && r.StartDate >= first && r.StartDate < next)
            .OrderBy(r => r.StartDate).ThenBy(r => r.Id)
            .ToListAsync(cancellationToken);
        var ids = rentals.Select(r => r.Id).ToList();
        var invoiced = await db.Invoices
            .Where(i => ids.Contains(i.RentalId))
            .Select(i => i.RentalId)
            .ToListAsync(cancellationToken);

        var entries = rentals
            .Select(r => new StatementEntryDto(
                r.Number, r.Equipment.Name, HirePeriod.Days(r.StartDate, r.EndDate), r.Currency,
                !invoiced.Contains(r.Id), Total(r)))
            .ToList();
        return new StatementDto(customerId, month, entries);
    }

    private static decimal Total(Rental rental)
    {
        var perDay = (double)rental.DailyRate * rental.Quantity;
        var net = perDay * HirePeriod.Days(rental.StartDate, rental.EndDate);
        if (rental.DamageWaiver)
        {
            net *= 1.08;
        }

        net += perDay * HirePeriod.LateDays(rental) * 1.25;
        return (decimal)Math.Round(net * (1 + (double)rental.PickupDepot.TaxRate), 2);
    }
}
