namespace Quillfern.Domain.Entities;

public class AuditEntry
{
    public int Id { get; set; }
    public required string Actor { get; set; }
    public required string Action { get; set; }
    public required string Subject { get; set; }
    public DateTime AtUtc { get; set; }
}
