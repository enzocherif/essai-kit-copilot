using Microsoft.Extensions.DependencyInjection;
using Quillfern.Services.Reminders;
using Quillfern.Tests.Support;

namespace Quillfern.Tests;

public sealed class ReminderTests : IDisposable
{
    private readonly ApiFactory _api = new();

    public void Dispose() => _api.Dispose();

    [Fact]
    public async Task Customer_is_reminded_once_on_the_last_morning()
    {
        var rental = await _api.BookAsync(await _api.AddEquipmentAsync(), await _api.AddCustomerAsync());
        await _api.PostAsync($"/api/rentals/{rental.Id}/pickup");

        _api.Clock.Now = new DateTimeOffset(2024, 5, 8, 13, 59, 0, TimeSpan.Zero);
        Assert.Equal(0, await RunAsync());
        _api.Clock.Now = new DateTimeOffset(2024, 5, 8, 14, 0, 0, TimeSpan.Zero);
        Assert.Equal(1, await RunAsync());
        Assert.Equal(0, await RunAsync());

        Assert.Equal("ada@example.test", Assert.Single(_api.Sender.Messages).To);
    }

    [Fact]
    public async Task Returned_rentals_are_not_reminded()
    {
        var rental = await _api.BookAsync(await _api.AddEquipmentAsync(), await _api.AddCustomerAsync());
        await _api.PostAsync($"/api/rentals/{rental.Id}/pickup");
        await _api.PostAsync($"/api/rentals/{rental.Id}/return");

        _api.Clock.Now = new DateTimeOffset(2024, 5, 9, 0, 0, 0, TimeSpan.Zero);
        Assert.Equal(0, await RunAsync());
    }

    private async Task<int> RunAsync()
    {
        using var scope = _api.Services.CreateScope();
        return await scope.ServiceProvider.GetRequiredService<IReminderService>().SendDueAsync(CancellationToken.None);
    }
}
