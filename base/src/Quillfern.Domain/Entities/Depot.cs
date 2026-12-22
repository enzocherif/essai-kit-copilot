namespace Quillfern.Domain.Entities;

public class Depot
{
    public int Id { get; set; }
    public required string Code { get; set; }
    public required string Name { get; set; }

    /// <summary>IANA identifier, for example <c>Europe/Lisbon</c>.</summary>
    public required string TimeZoneId { get; set; }

    public required string Currency { get; set; }
    public decimal TaxRate { get; set; }
}
