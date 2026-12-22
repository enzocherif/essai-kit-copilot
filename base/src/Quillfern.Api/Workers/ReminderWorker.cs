using Microsoft.Extensions.Options;
using Quillfern.Services.Reminders;

namespace Quillfern.Api.Workers;

/// <summary>Sends the reminders at a regular interval, see docs/operations.md.</summary>
public sealed class ReminderWorker(
    IServiceProvider services, IOptions<ReminderOptions> options, ILogger<ReminderWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!options.Value.Enabled)
        {
            logger.LogInformation("Reminders are disabled in this instance");
            return;
        }

        using var scope = services.CreateScope();
        var reminders = scope.ServiceProvider.GetRequiredService<IReminderService>();
        using var timer = new PeriodicTimer(options.Value.Interval);
        while (await timer.WaitForNextTickAsync(stoppingToken))
        {
            try
            {
                var sent = await reminders.SendDueAsync(stoppingToken);
                if (sent > 0)
                {
                    logger.LogInformation("{Count} reminder(s) sent", sent);
                }
            }
            catch (Exception exception) when (exception is not OperationCanceledException)
            {
                logger.LogError(exception, "Reminder run failed");
            }
        }
    }
}
