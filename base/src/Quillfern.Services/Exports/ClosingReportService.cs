using Microsoft.EntityFrameworkCore;
using Quillfern.Domain.Exceptions;
using Quillfern.Domain.Staff;
using Quillfern.Domain.Time;
using Quillfern.Services.Data;

namespace Quillfern.Services.Exports;

public sealed record ClosingReportLineDto(
    string RentalNumber, string Customer, string Equipment, int Quantity, DateTime ReturnedAt, int DaysLate, decimal DepositReleased);

public sealed record ClosingReportDto(string Depot, DateOnly Date, IReadOnlyList<ClosingReportLineDto> Returns);

public interface IClosingReportService
{
    /// <summary>What came back to a depot on a given day.</summary>
    Task<ClosingReportDto> GetAsync(string depotCode, DateOnly date, StaffMember staff, CancellationToken cancellationToken);

    Task<string> GetCsvAsync(string depotCode, DateOnly date, StaffMember staff, CancellationToken cancellationToken);
}

public sealed class ClosingReportService(QuillfernDbContext db) : IClosingReportService
{
    public async Task<ClosingReportDto> GetAsync(string depotCode, DateOnly date, StaffMember staff, CancellationToken cancellationToken)
    {
        var depot = await db.Depots.AsNoTracking().SingleOrDefaultAsync(d => d.Code == depotCode, cancellationToken)
            ?? throw new NotFoundException("Depot", depotCode);
        if (!staff.WorksAt(depot.Code))
        {
            throw new AccessDeniedException($"The closing report of {depot.Code} is for its own staff.");
        }

        var start = date.ToDateTime(TimeOnly.MinValue, DateTimeKind.Utc);
        var end = start.AddDays(1);
        var rentals = await db.Rentals.AsNoTracking()
            .Include(r => r.Customer)
            .Include(r => r.Equipment)
            .Where(r => r.ReturnDepotId == depot.Id && r.ReturnedAtUtc >= start && r.ReturnedAtUtc < end)
            .OrderBy(r => r.ReturnedAtUtc).ThenBy(r => r.Id)
            .ToListAsync(cancellationToken);

        var lines = rentals
            .Select(r => new ClosingReportLineDto(
                r.Number, r.Customer.Name, r.Equipment.Name, r.Quantity,
                r.ReturnedAtUtc!.Value, HirePeriod.LateDays(r), r.DepositAmount))
            .ToList();
        return new ClosingReportDto(depot.Code, date, lines);
    }

    public async Task<string> GetCsvAsync(string depotCode, DateOnly date, StaffMember staff, CancellationToken cancellationToken)
    {
        var report = await GetAsync(depotCode, date, staff, cancellationToken);
        var csv = new CsvBuilder("rental", "customer", "equipment", "quantity", "returned_at", "days_late", "deposit_released");
        foreach (var line in report.Returns)
        {
            csv.Row(line.RentalNumber, line.Customer, line.Equipment, line.Quantity, line.ReturnedAt, line.DaysLate, line.DepositReleased);
        }

        return csv.ToString();
    }
}
