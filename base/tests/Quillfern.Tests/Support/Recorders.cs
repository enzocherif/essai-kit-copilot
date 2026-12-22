using System.Collections.Concurrent;
using Quillfern.Domain.Exceptions;
using Quillfern.Services.Deposits;
using Quillfern.Services.Reminders;

namespace Quillfern.Tests.Support;

public sealed class RecordingDepositGateway : IDepositGateway
{
    private int _next;

    public ConcurrentDictionary<string, decimal> Held { get; } = new();
    public bool Declines { get; set; }

    public Task<string> AuthorizeAsync(int customerId, decimal amount, string currency, CancellationToken cancellationToken)
    {
        if (Declines)
        {
            throw new DepositDeclinedException("The card was refused.");
        }

        var reference = $"hold-{Interlocked.Increment(ref _next)}";
        Held[reference] = amount;
        return Task.FromResult(reference);
    }

    public Task ReleaseAsync(string reference, CancellationToken cancellationToken)
    {
        Held.TryRemove(reference, out _);
        return Task.CompletedTask;
    }
}

public sealed class RecordingSender : INotificationSender
{
    public ConcurrentQueue<NotificationMessage> Messages { get; } = new();

    public Task SendAsync(NotificationMessage message, CancellationToken cancellationToken)
    {
        Messages.Enqueue(message);
        return Task.CompletedTask;
    }
}
