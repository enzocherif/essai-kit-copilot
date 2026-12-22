using Quillfern.Domain.Entities;

namespace Quillfern.Domain.Time;

public static class DepotTime
{
    public static TimeZoneInfo Zone(Depot depot) => TimeZoneInfo.FindSystemTimeZoneById(depot.TimeZoneId);

    /// <summary>The UTC moment at which the clock of the depot shows the given date and time.</summary>
    public static DateTime ToUtc(DateOnly date, TimeOnly time, Depot depot) =>
        TimeZoneInfo.ConvertTimeToUtc(date.ToDateTime(time), Zone(depot));
}
