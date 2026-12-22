using Quillfern.Domain.Entities;

namespace Quillfern.Domain.Time;

public static class HirePeriod
{
    /// <summary>Days charged, first and last included.</summary>
    public static int Days(DateOnly start, DateOnly end) => end.DayNumber - start.DayNumber + 1;

    /// <summary>Days between the last hire day and the return, 0 when the machine is not back or came back on time.</summary>
    public static int LateDays(Rental rental)
    {
        if (rental.ReturnedAtUtc is not { } returned)
        {
            return 0;
        }

        var day = DateOnly.FromDateTime(returned);
        return Math.Max(0, day.DayNumber - rental.EndDate.DayNumber);
    }
}
