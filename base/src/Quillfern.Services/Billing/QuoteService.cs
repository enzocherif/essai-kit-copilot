using Microsoft.EntityFrameworkCore;
using Quillfern.Domain.Exceptions;
using Quillfern.Domain.Time;
using Quillfern.Services.Data;

namespace Quillfern.Services.Billing;

public interface IQuoteService
{
    Task<QuoteDto> QuoteAsync(QuoteRequest request, CancellationToken cancellationToken);
}

public sealed class QuoteService(QuillfernDbContext db) : IQuoteService
{
    public async Task<QuoteDto> QuoteAsync(QuoteRequest request, CancellationToken cancellationToken)
    {
        if (request.Quantity < 1 || request.EndDate < request.StartDate)
        {
            throw new InvalidRequestException("A quote needs at least one unit and one day.");
        }

        var equipment = await db.Equipment.AsNoTracking().Include(e => e.Depot)
            .SingleOrDefaultAsync(e => e.Id == request.EquipmentId, cancellationToken)
            ?? throw new NotFoundException("Equipment", request.EquipmentId);

        var days = HirePeriod.Days(request.StartDate, request.EndDate);
        var hire = equipment.DailyRate * request.Quantity * days;
        var lines = new List<PriceLineDto> { new("Hire", Math.Round(hire, 2)) };
        var net = hire;
        if (request.DamageWaiver)
        {
            var waiver = hire * 0.08m;
            net += waiver;
            lines.Add(new PriceLineDto("Damage waiver", Math.Round(waiver, 2)));
        }

        var tax = net * equipment.Depot.TaxRate;
        return new QuoteDto(
            equipment.Depot.Currency, days, lines,
            Math.Round(net, 2), Math.Round(tax, 2), Math.Round(net + tax, 2));
    }
}
