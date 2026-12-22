namespace Quillfern.Services.Catalogue;

public sealed record EquipmentDto(
    int Id, string Sku, string Name, string Category, string Depot, decimal DailyRate, string Currency, int UnitsOwned);

public sealed record CreateEquipmentRequest(
    string Sku, string Name, string Category, string Depot, decimal DailyRate, int UnitsOwned);

public sealed record CategoryDto(string Name, int Count);

public sealed record AvailabilityDto(int EquipmentId, DateOnly From, DateOnly To, int UnitsFree);

public sealed record PageDto<T>(IReadOnlyList<T> Items, int Page, int PageSize, int Total);
