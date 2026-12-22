using Quillfern.Domain.Entities;

namespace Quillfern.Services.Rentals;

public sealed record BookRentalRequest(
    int CustomerId, int EquipmentId, int Quantity, DateOnly StartDate, DateOnly EndDate,
    string? ReturnDepot = null, bool DamageWaiver = false);

public sealed record RentalDto(
    int Id, string Number, RentalStatus Status, int EquipmentId, string Equipment, int Quantity,
    string PickupDepot, string ReturnDepot, DateOnly StartDate, DateOnly EndDate,
    decimal DailyRate, string Currency, bool DamageWaiver, decimal DepositAmount,
    string CustomerName, string CustomerEmail, string? CustomerPhone);
