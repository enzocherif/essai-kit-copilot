using Microsoft.EntityFrameworkCore;
using Quillfern.Domain.Entities;
using Quillfern.Domain.Exceptions;
using Quillfern.Domain.Money;
using Quillfern.Domain.Staff;
using Quillfern.Domain.Time;
using Quillfern.Services.Audit;
using Quillfern.Services.Data;
using Quillfern.Services.Deposits;

namespace Quillfern.Services.Rentals;

public sealed class RentalService(
    QuillfernDbContext db,
    IAvailabilityService availability,
    IDepositGateway deposits,
    IAuditLog audit,
    TimeProvider time) : IRentalService
{
    private const int DepositDays = 2;
    private static readonly TimeOnly ReminderTime = new(8, 0);

    public async Task<IReadOnlyList<RentalDto>> ListAsync(StaffMember staff, CancellationToken cancellationToken)
    {
        var query = WithDetails().AsNoTracking();
        if (!staff.IsBackOffice)
        {
            query = query.Where(r => r.PickupDepot.Code == staff.DepotCode);
        }

        var rentals = await query.OrderByDescending(r => r.Id).ToListAsync(cancellationToken);
        return rentals.Select(ToDto).ToList();
    }

    public async Task<RentalDto> GetAsync(int id, StaffMember staff, CancellationToken cancellationToken) =>
        ToDto(await LoadAsync(id, staff, cancellationToken));

    public async Task<RentalDto> BookAsync(BookRentalRequest request, StaffMember staff, CancellationToken cancellationToken)
    {
        if (request.Quantity < 1)
        {
            throw new InvalidRequestException("At least one unit is needed.");
        }

        if (request.EndDate < request.StartDate)
        {
            throw new InvalidRequestException("The hire ends before it starts.");
        }

        var equipment = await db.Equipment.Include(e => e.Depot)
            .SingleOrDefaultAsync(e => e.Id == request.EquipmentId, cancellationToken)
            ?? throw new NotFoundException("Equipment", request.EquipmentId);
        if (!staff.WorksAt(equipment.Depot.Code))
        {
            throw new AccessDeniedException($"This equipment is hired out by {equipment.Depot.Code}.");
        }

        var customer = await db.Customers.FindAsync([request.CustomerId], cancellationToken)
            ?? throw new NotFoundException("Customer", request.CustomerId);

        var returnDepot = equipment.Depot;
        if (request.ReturnDepot is not null)
        {
            returnDepot = await db.Depots.SingleOrDefaultAsync(d => d.Code == request.ReturnDepot, cancellationToken)
                ?? throw new NotFoundException("Depot", request.ReturnDepot);
        }

        var stock = await availability.GetAsync(equipment.Id, request.StartDate, request.EndDate, cancellationToken);
        if (stock.UnitsFree < request.Quantity)
        {
            throw new ConflictException($"Only {stock.UnitsFree} unit(s) of {equipment.Sku} are free over this period.");
        }

        var currency = equipment.Depot.Currency;
        var deposit = MoneyRules.Round(equipment.DailyRate * request.Quantity * DepositDays, currency);
        var reference = await deposits.AuthorizeAsync(customer.Id, deposit, currency, cancellationToken);

        var rental = new Rental
        {
            Number = $"R-{Guid.NewGuid().ToString("N")[..10].ToUpperInvariant()}",
            Customer = customer,
            Equipment = equipment,
            Quantity = request.Quantity,
            PickupDepot = equipment.Depot,
            ReturnDepot = returnDepot,
            StartDate = request.StartDate,
            EndDate = request.EndDate,
            DailyRate = equipment.DailyRate,
            Currency = currency,
            DamageWaiver = request.DamageWaiver,
            Status = RentalStatus.Reserved,
            DepositReference = reference,
            DepositAmount = deposit,
            CreatedAtUtc = time.GetUtcNow().UtcDateTime
        };
        db.Rentals.Add(rental);
        db.Reminders.Add(new Reminder
        {
            Rental = rental,
            DueAtUtc = DepotTime.ToUtc(rental.EndDate, ReminderTime, returnDepot),
            Status = ReminderStatus.Pending
        });
        audit.Record(staff, "rental.booked", rental.Number);
        await db.SaveChangesAsync(cancellationToken);
        return ToDto(rental);
    }

    public async Task<RentalDto> PickUpAsync(int id, StaffMember staff, CancellationToken cancellationToken)
    {
        var rental = await LoadAsync(id, staff, cancellationToken);
        EnsureStatus(rental, RentalStatus.Reserved);
        rental.Status = RentalStatus.Out;
        rental.PickedUpAtUtc = time.GetUtcNow().UtcDateTime;
        audit.Record(staff, "rental.picked-up", rental.Number);
        await db.SaveChangesAsync(cancellationToken);
        return ToDto(rental);
    }

    public async Task<RentalDto> ReturnAsync(int id, StaffMember staff, CancellationToken cancellationToken)
    {
        var rental = await LoadAsync(id, staff, cancellationToken);
        EnsureStatus(rental, RentalStatus.Out);
        rental.Status = RentalStatus.Returned;
        rental.ReturnedAtUtc = time.GetUtcNow().UtcDateTime;
        audit.Record(staff, "rental.returned", rental.Number);
        await db.SaveChangesAsync(cancellationToken);
        await deposits.ReleaseAsync(rental.DepositReference, CancellationToken.None);
        return ToDto(rental);
    }

    public async Task<RentalDto> CancelAsync(int id, StaffMember staff, CancellationToken cancellationToken)
    {
        var rental = await LoadAsync(id, staff, cancellationToken);
        EnsureStatus(rental, RentalStatus.Reserved);
        rental.Status = RentalStatus.Cancelled;
        audit.Record(staff, "rental.cancelled", rental.Number);
        await db.SaveChangesAsync(cancellationToken);
        await deposits.ReleaseAsync(rental.DepositReference, CancellationToken.None);
        return ToDto(rental);
    }

    private async Task<Rental> LoadAsync(int id, StaffMember staff, CancellationToken cancellationToken)
    {
        var rental = await WithDetails().SingleOrDefaultAsync(r => r.Id == id, cancellationToken)
            ?? throw new NotFoundException("Rental", id);
        DepotAccess.EnsureAllowed(staff, rental);
        return rental;
    }

    private IQueryable<Rental> WithDetails() => db.Rentals
        .Include(r => r.Customer)
        .Include(r => r.Equipment)
        .Include(r => r.PickupDepot)
        .Include(r => r.ReturnDepot);

    private static void EnsureStatus(Rental rental, RentalStatus expected)
    {
        if (rental.Status != expected)
        {
            throw new ConflictException($"Rental {rental.Number} is {rental.Status}, it should be {expected}.");
        }
    }

    private static RentalDto ToDto(Rental r) => new(
        r.Id, r.Number, r.Status, r.EquipmentId, r.Equipment.Name, r.Quantity,
        r.PickupDepot.Code, r.ReturnDepot.Code, r.StartDate, r.EndDate,
        r.DailyRate, r.Currency, r.DamageWaiver, r.DepositAmount,
        r.Customer.Name, r.Customer.Email, r.Customer.Phone);
}
