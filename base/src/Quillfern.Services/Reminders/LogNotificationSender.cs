using Microsoft.Extensions.Logging;

namespace Quillfern.Services.Reminders;

/// <summary>Writes the messages to the log instead of sending them.</summary>
public sealed class LogNotificationSender(ILogger<LogNotificationSender> logger) : INotificationSender
{
    public Task SendAsync(NotificationMessage message, CancellationToken cancellationToken)
    {
        logger.LogInformation("Message: {Subject}", message.Subject);
        return Task.CompletedTask;
    }
}
