namespace Quillfern.Domain.Entities;

public enum ReminderStatus
{
    Pending,
    Sent,
    Failed
}

/// <summary>Message to send to the customer of a rental at a given moment.</summary>
public class Reminder
{
    public int Id { get; set; }
    public int RentalId { get; set; }
    public Rental Rental { get; set; } = null!;
    public DateTime DueAtUtc { get; set; }
    public ReminderStatus Status { get; set; }
    public int Attempts { get; set; }
    public string? LastError { get; set; }
    public DateTime? SentAtUtc { get; set; }
}
