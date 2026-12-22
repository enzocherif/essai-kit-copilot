using Microsoft.EntityFrameworkCore;
using Quillfern.Domain.Entities;
using Quillfern.Domain.Exceptions;
using Quillfern.Domain.Staff;
using Quillfern.Domain.Time;
using Quillfern.Services.Audit;
using Quillfern.Services.Data;
using Quillfern.Services.Rentals;

namespace Quillfern.Services.Billing;

public interface IInvoiceService
{
    Task<InvoiceDto> IssueAsync(int rentalId, StaffMember staff, CancellationToken cancellationToken);
    Task<InvoiceDto> GetAsync(int id, StaffMember staff, CancellationToken cancellationToken);
}

public sealed class InvoiceService(QuillfernDbContext db, IAuditLog audit, TimeProvider time) : IInvoiceService
{
    public async Task<InvoiceDto> IssueAsync(int rentalId, StaffMember staff, CancellationToken cancellationToken)
    {
        var rental = await db.Rentals.Include(r => r.PickupDepot)
            .SingleOrDefaultAsync(r => r.Id == rentalId, cancellationToken)
            ?? throw new NotFoundException("Rental", rentalId);
        DepotAccess.EnsureAllowed(staff, rental);

        if (rental.Status != RentalStatus.Returned)
        {
            throw new ConflictException($"Rental {rental.Number} is not returned yet.");
        }

        if (await db.Invoices.AnyAsync(i => i.RentalId == rentalId, cancellationToken))
        {
            throw new ConflictException($"Rental {rental.Number} is already invoiced.");
        }

        var lines = new List<InvoiceLine>();
        var hire = Math.Round(rental.DailyRate * rental.Quantity * HirePeriod.Days(rental.StartDate, rental.EndDate), 2);
        lines.Add(new InvoiceLine { Position = 1, Description = "Hire", Amount = hire });
        if (rental.DamageWaiver)
        {
            lines.Add(new InvoiceLine { Position = 2, Description = "Damage waiver", Amount = Math.Round(hire * 0.08m, 2) });
        }

        var lateDays = HirePeriod.LateDays(rental);
        if (lateDays > 0)
        {
            var late = Math.Round(rental.DailyRate * rental.Quantity * lateDays * 1.25m, 2);
            lines.Add(new InvoiceLine { Position = 3, Description = "Late return", Amount = late });
        }

        var net = lines.Sum(l => l.Amount);
        var tax = Math.Round(net * rental.PickupDepot.TaxRate, 2);
        var now = time.GetUtcNow().UtcDateTime;
        var invoice = new Invoice
        {
            Number = $"INV-{now.Year}-{await db.Invoices.CountAsync(cancellationToken) + 1:D5}",
            Rental = rental,
            IssuedAtUtc = now,
            Currency = rental.Currency,
            Net = net,
            Tax = tax,
            Total = net + tax,
            Lines = lines
        };
        db.Invoices.Add(invoice);
        audit.Record(staff, "invoice.issued", invoice.Number);
        await db.SaveChangesAsync(cancellationToken);
        return ToDto(invoice);
    }

    public async Task<InvoiceDto> GetAsync(int id, StaffMember staff, CancellationToken cancellationToken)
    {
        var invoice = await db.Invoices.AsNoTracking()
            .Include(i => i.Lines)
            .Include(i => i.Rental).ThenInclude(r => r.PickupDepot)
            .SingleOrDefaultAsync(i => i.Id == id, cancellationToken)
            ?? throw new NotFoundException("Invoice", id);
        DepotAccess.EnsureAllowed(staff, invoice.Rental);
        return ToDto(invoice);
    }

    private static InvoiceDto ToDto(Invoice i) => new(
        i.Id, i.Number, i.Rental.Number, i.IssuedAtUtc, i.Currency,
        i.Lines.OrderBy(l => l.Position).Select(l => new PriceLineDto(l.Description, l.Amount)).ToList(),
        i.Net, i.Tax, i.Total);
}
