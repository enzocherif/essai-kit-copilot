using Microsoft.EntityFrameworkCore;
using Quillfern.Services.Data;

namespace Quillfern.Services.Exports;

public interface IInvoiceExportService
{
    /// <summary>Invoices issued between two UTC days, both included.</summary>
    Task<string> ExportAsync(DateOnly from, DateOnly to, CancellationToken cancellationToken);
}

public sealed class InvoiceExportService(QuillfernDbContext db) : IInvoiceExportService
{
    public async Task<string> ExportAsync(DateOnly from, DateOnly to, CancellationToken cancellationToken)
    {
        var start = from.ToDateTime(TimeOnly.MinValue, DateTimeKind.Utc);
        var end = to.AddDays(1).ToDateTime(TimeOnly.MinValue, DateTimeKind.Utc);
        var invoices = await db.Invoices.AsNoTracking()
            .Where(i => i.IssuedAtUtc >= start && i.IssuedAtUtc < end)
            .OrderBy(i => i.Number)
            .Select(i => new { i.Number, i.IssuedAtUtc, Customer = i.Rental.Customer.Name, i.Currency, i.Net, i.Tax, i.Total })
            .ToListAsync(cancellationToken);

        var csv = new CsvBuilder("number", "issued_on", "customer", "currency", "net", "tax", "total");
        foreach (var i in invoices)
        {
            csv.Row(i.Number, DateOnly.FromDateTime(i.IssuedAtUtc), i.Customer, i.Currency, i.Net, i.Tax, i.Total);
        }

        return csv.ToString();
    }
}
