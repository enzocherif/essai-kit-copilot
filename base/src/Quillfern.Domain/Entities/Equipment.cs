namespace Quillfern.Domain.Entities;

/// <summary>A type of machine owned by a depot, in one or more units.</summary>
public class Equipment
{
    public int Id { get; set; }
    public required string Sku { get; set; }
    public required string Name { get; set; }
    public required string Category { get; set; }
    public int DepotId { get; set; }
    public Depot Depot { get; set; } = null!;
    public decimal DailyRate { get; set; }
    public int UnitsOwned { get; set; }
}
