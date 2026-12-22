namespace Quillfern.Services.Deposits;

/// <summary>The payment provider which blocks the deposit on the card of the customer.</summary>
public interface IDepositGateway
{
    /// <summary>Blocks the amount and returns the reference of the hold.</summary>
    /// <exception cref="Quillfern.Domain.Exceptions.DepositDeclinedException">The provider refuses.</exception>
    Task<string> AuthorizeAsync(int customerId, decimal amount, string currency, CancellationToken cancellationToken);

    /// <summary>Gives a hold back to the customer.</summary>
    Task ReleaseAsync(string reference, CancellationToken cancellationToken);
}
