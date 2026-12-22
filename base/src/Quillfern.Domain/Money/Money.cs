namespace Quillfern.Domain.Money;

public static class MoneyRules
{
    /// <summary>Number of decimals of the smallest unit of a currency.</summary>
    public static int Decimals(string currency) => currency switch
    {
        "CLP" => 0,
        "USD" or "EUR" => 2,
        _ => throw new ArgumentOutOfRangeException(nameof(currency), currency, "Unknown currency.")
    };

    public static decimal Round(decimal amount, string currency) =>
        Math.Round(amount, Decimals(currency), MidpointRounding.AwayFromZero);
}
