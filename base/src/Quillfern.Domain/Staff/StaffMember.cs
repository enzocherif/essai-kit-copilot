namespace Quillfern.Domain.Staff;

public enum StaffRole
{
    Clerk,
    Manager,
    BackOffice
}

/// <summary>The person behind a request. <see cref="DepotCode"/> is null for the back office.</summary>
public sealed record StaffMember(string Id, StaffRole Role, string? DepotCode)
{
    public bool IsBackOffice => Role == StaffRole.BackOffice;

    public bool WorksAt(string depotCode) =>
        IsBackOffice || string.Equals(DepotCode, depotCode, StringComparison.OrdinalIgnoreCase);
}
