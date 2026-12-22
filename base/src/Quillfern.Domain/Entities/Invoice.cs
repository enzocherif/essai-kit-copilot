namespace Quillfern.Domain.Entities;

public class Invoice
{
    public int Id { get; set; }
    public required string Number { get; set; }
    public int RentalId { get; set; }
    public Rental Rental { get; set; } = null!;
    public DateTime IssuedAtUtc { get; set; }
    public required string Currency { get; set; }
    public decimal Net { get; set; }
    public decimal Tax { get; set; }
    public decimal Total { get; set; }
    public List<InvoiceLine> Lines { get; set; } = [];
}
