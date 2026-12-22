namespace Quillfern.Domain.Entities;

public class InvoiceLine
{
    public int Id { get; set; }
    public int InvoiceId { get; set; }
    public int Position { get; set; }
    public required string Description { get; set; }
    public decimal Amount { get; set; }
}
