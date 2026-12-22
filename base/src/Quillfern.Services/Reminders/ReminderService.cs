using System.Globalization;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using Quillfern.Domain.Entities;
using Quillfern.Services.Data;

namespace Quillfern.Services.Reminders;

public interface IReminderService
{
    /// <summary>One run: sends the reminders that are due and returns how many were sent.</summary>
    Task<int> SendDueAsync(CancellationToken cancellationToken);
}

public sealed class ReminderService(
    QuillfernDbContext db, INotificationSender sender, IOptions<ReminderOptions> options, TimeProvider time) : IReminderService
{
    public async Task<int> SendDueAsync(CancellationToken cancellationToken)
    {
        var now = time.GetUtcNow().UtcDateTime;
        var due = await db.Reminders
            .Include(r => r.Rental).ThenInclude(r => r.Customer)
            .Include(r => r.Rental).ThenInclude(r => r.Equipment)
            .Include(r => r.Rental).ThenInclude(r => r.ReturnDepot)
            .Where(r => r.Status == ReminderStatus.Pending && r.DueAtUtc <= now && r.Rental.Status == RentalStatus.Out)
            .OrderBy(r => r.DueAtUtc).ThenBy(r => r.Id)
            .Take(options.Value.BatchSize)
            .ToListAsync(cancellationToken);

        foreach (var reminder in due)
        {
            reminder.Attempts++;
            await sender.SendAsync(Compose(reminder.Rental), cancellationToken);
            reminder.Status = ReminderStatus.Sent;
            reminder.SentAtUtc = now;
        }

        await db.SaveChangesAsync(cancellationToken);
        return due.Count;
    }

    private static NotificationMessage Compose(Rental rental)
    {
        var day = rental.EndDate.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
        return new NotificationMessage(
            rental.Customer.Email,
            $"Your hire {rental.Number} ends today",
            $"Please bring back {rental.Quantity} x {rental.Equipment.Name} to {rental.ReturnDepot.Name} on {day}.");
    }
}
