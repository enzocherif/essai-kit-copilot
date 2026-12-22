namespace Quillfern.Services.Billing;

public sealed record PriceLineDto(string Description, decimal Amount);

public sealed record QuoteRequest(int EquipmentId, int Quantity, DateOnly StartDate, DateOnly EndDate, bool DamageWaiver = false);

public sealed record QuoteDto(
    string Currency, int Days, IReadOnlyList<PriceLineDto> Lines, decimal Net, decimal Tax, decimal Total);

public sealed record InvoiceDto(
    int Id, string Number, string RentalNumber, DateTime IssuedAtUtc, string Currency,
    IReadOnlyList<PriceLineDto> Lines, decimal Net, decimal Tax, decimal Total);

public sealed record StatementEntryDto(
    string RentalNumber, string Equipment, int Days, string Currency, bool Estimated, decimal Total);

public sealed record StatementDto(int CustomerId, string Month, IReadOnlyList<StatementEntryDto> Entries);
