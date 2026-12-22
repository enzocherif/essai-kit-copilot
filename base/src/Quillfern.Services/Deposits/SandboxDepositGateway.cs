using Microsoft.Extensions.Logging;

namespace Quillfern.Services.Deposits;

/// <summary>Accepts everything. Used until the contract with the provider is signed.</summary>
public sealed class SandboxDepositGateway(ILogger<SandboxDepositGateway> logger) : IDepositGateway
{
    public Task<string> AuthorizeAsync(int customerId, decimal amount, string currency, CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var reference = $"hold-{Guid.NewGuid():N}";
        logger.LogInformation("Deposit {Reference} held for customer {CustomerId}", reference, customerId);
        return Task.FromResult(reference);
    }

    public Task ReleaseAsync(string reference, CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        logger.LogInformation("Deposit {Reference} released", reference);
        return Task.CompletedTask;
    }
}
