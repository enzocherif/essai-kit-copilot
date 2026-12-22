using Quillfern.Domain.Money;
using Quillfern.Domain.Staff;
using Quillfern.Domain.Time;

namespace Quillfern.Tests;

public sealed class DomainTests
{
    [Theory]
    [InlineData("USD", "2.345", "2.35")]
    [InlineData("EUR", "-2.345", "-2.35")]
    [InlineData("CLP", "10.5", "11")]
    public void Money_is_rounded_to_the_currency(string currency, string amount, string expected)
    {
        var culture = System.Globalization.CultureInfo.InvariantCulture;
        Assert.Equal(decimal.Parse(expected, culture), MoneyRules.Round(decimal.Parse(amount, culture), currency));
    }

    [Fact]
    public void Both_ends_of_a_hire_are_charged() =>
        Assert.Equal(3, HirePeriod.Days(new DateOnly(2024, 5, 6), new DateOnly(2024, 5, 8)));

    [Fact]
    public void Back_office_works_everywhere()
    {
        Assert.True(new StaffMember("s", StaffRole.BackOffice, null).WorksAt("LIS"));
        Assert.False(new StaffMember("s", StaffRole.Manager, "BLD").WorksAt("LIS"));
    }
}
