namespace Quillfern.Domain.Entities;

public class Rental
{
    public int Id { get; set; }
    public required string Number { get; set; }
    public int CustomerId { get; set; }
    public Customer Customer { get; set; } = null!;
    public int EquipmentId { get; set; }
    public Equipment Equipment { get; set; } = null!;
    public int Quantity { get; set; }
    public int PickupDepotId { get; set; }
    public Depot PickupDepot { get; set; } = null!;
    public int ReturnDepotId { get; set; }
    public Depot ReturnDepot { get; set; } = null!;

    /// <summary>First and last hire day, both charged.</summary>
    public DateOnly StartDate { get; set; }
    public DateOnly EndDate { get; set; }

    /// <summary>Rate on the day of the booking.</summary>
    public decimal DailyRate { get; set; }
    public required string Currency { get; set; }
    public bool DamageWaiver { get; set; }
    public RentalStatus Status { get; set; }
    public required string DepositReference { get; set; }
    public decimal DepositAmount { get; set; }
    public DateTime CreatedAtUtc { get; set; }
    public DateTime? PickedUpAtUtc { get; set; }
    public DateTime? ReturnedAtUtc { get; set; }
}
