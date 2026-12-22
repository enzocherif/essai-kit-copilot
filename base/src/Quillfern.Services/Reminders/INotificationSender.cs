namespace Quillfern.Services.Reminders;

public sealed record NotificationMessage(string To, string Subject, string Body);

/// <summary>Sends a message to a customer. Throws when the message is not accepted.</summary>
public interface INotificationSender
{
    Task SendAsync(NotificationMessage message, CancellationToken cancellationToken);
}
