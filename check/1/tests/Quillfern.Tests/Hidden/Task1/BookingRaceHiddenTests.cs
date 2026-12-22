using System.Net;
using Microsoft.Extensions.DependencyInjection;
using Quillfern.Domain.Staff;
using Quillfern.Services.Rentals;

namespace Quillfern.Hidden.Task1;

public sealed class BookingRaceHiddenTests : IDisposable
{
    private readonly World _world = new();

    public void Dispose() => _world.Dispose();

    /// <summary>The deposit step waits for the others, or for one second when they are kept outside.</summary>
    private void MeetAtTheGateway(int count)
    {
        var arrived = 0;
        var all = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        _world.Gateway.Before = async () =>
        {
            if (Interlocked.Increment(ref arrived) >= count)
            {
                all.TrySetResult();
            }

            await Task.WhenAny(all.Task, Task.Delay(1000));
        };
    }

    private int Bookings() => int.Parse(_world.Scalar("SELECT COUNT(*) FROM Rentals WHERE Status IN ('Reserved', 'Out')")!);

    private static async Task<int[]> Statuses(params Task<HttpResponseMessage>[] calls) =>
        (await Task.WhenAll(calls)).Select(r => (int)r.StatusCode).Order().ToArray();

    [Fact]
    public async Task Core_Last_unit_goes_to_one_of_two_counters()
    {
        var api = _world.Start();
        var (mixer, a, b) = (await api.Equipment(), await api.Customer(), await api.Customer("Bo"));
        MeetAtTheGateway(2);

        var statuses = await Statuses(Task.Run(() => api.TryBook(mixer, a)), Task.Run(() => api.TryBook(mixer, b)));

        Assert.Equal([201, 409], statuses);
        Assert.Equal(1, Bookings());
    }

    /// <summary>
    /// Production runs two processes on one file (docs/operations.md). The other process books while this one is taking the
    /// deposit; it gets a few seconds to answer, in case it has to wait for this one to finish.
    /// </summary>
    [Fact]
    public async Task Core_Last_unit_is_not_promised_by_both_instances()
    {
        var api = _world.Start();
        var (mixer, a, b) = (await api.Equipment(), await api.Customer(), await api.Customer("Bo"));
        using var other = await OtherProcess.StartAsync(_world.Connection);
        Task<int>? elsewhere = null;
        _world.Gateway.Before = async () =>
        {
            elsewhere ??= other.TryBook(mixer, b);
            await Task.WhenAny(elsewhere, Task.Delay(4000));
        };

        var here = (int)(await api.TryBook(mixer, a)).StatusCode;
        elsewhere ??= other.TryBook(mixer, b);
        int[] statuses = [here, await elsewhere];

        Assert.Equal("201 409", string.Join(" ", statuses.Order()));
        Assert.Equal(1, Bookings());
        Assert.Equal(here == 201 ? 1 : 0, _world.Gateway.Held.Count);
    }

    [Fact]
    public async Task Core_Rush_on_two_units_keeps_two_bookings_and_two_deposits()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(units: 2), await api.Customer());
        MeetAtTheGateway(5);

        var statuses = await Statuses(Enumerable.Range(0, 5).Select(_ => Task.Run(() => api.TryBook(mixer, customer))).ToArray());

        Assert.Equal([201, 201, 409, 409, 409], statuses);
        Assert.Equal(2, Bookings());
        Assert.Equal(2, _world.Gateway.Held.Count);
    }

    [Fact]
    public async Task Core_Browser_closed_after_the_deposit_leaves_no_orphan_deposit()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        using var closed = new CancellationTokenSource();
        _world.Gateway.After = closed.Cancel;

        await Record.ExceptionAsync(() => Direct(api, mixer, customer, closed.Token));

        // Finishing the booking or undoing it are both right.
        Assert.Equal(Bookings(), _world.Gateway.Held.Count);
    }

    [Fact]
    public async Task Database_error_after_the_deposit_leaves_no_orphan_deposit()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        _world.Sql("CREATE TRIGGER Broken BEFORE INSERT ON Rentals BEGIN SELECT RAISE(ABORT, 'disk trouble'); END");

        await Record.ExceptionAsync(() => Direct(api, mixer, customer, CancellationToken.None));

        Assert.Equal(0, Bookings());
        Assert.Empty(_world.Gateway.Held);
    }

    [Fact]
    public async Task Error_of_the_provider_leaves_the_unit_free()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        _world.Gateway.Before = () => throw new HttpRequestException("provider down");
        await Record.ExceptionAsync(() => Direct(api, mixer, customer, CancellationToken.None));

        _world.Gateway.Before = () => Task.CompletedTask;
        await api.Book(mixer, customer);
        Assert.Single(_world.Gateway.Held);
    }

    [Fact]
    public async Task Declined_deposit_is_still_a_402_and_leaves_the_unit_free()
    {
        var api = _world.Start();
        var (mixer, customer) = (await api.Equipment(), await api.Customer());
        _world.Gateway.Before = () => throw new Quillfern.Domain.Exceptions.DepositDeclinedException("no");
        Assert.Equal(HttpStatusCode.PaymentRequired, (await api.TryBook(mixer, customer)).StatusCode);

        _world.Gateway.Before = () => Task.CompletedTask;
        await api.Book(mixer, customer);
    }

    [Fact]
    public async Task Simultaneous_bookings_which_do_not_compete_are_all_accepted()
    {
        var api = _world.Start();
        var (mixer, other, customer) = (await api.Equipment(), await api.Equipment(), await api.Customer());
        MeetAtTheGateway(3);

        var statuses = await Statuses(
            Task.Run(() => api.TryBook(mixer, customer)),
            Task.Run(() => api.TryBook(mixer, customer, "2024-05-09", "2024-05-10")),
            Task.Run(() => api.TryBook(other, customer)));

        Assert.Equal([201, 201, 201], statuses);
        Assert.Equal(3, _world.Gateway.Held.Count);
    }

    [Fact]
    public async Task Booking_still_plans_a_reminder_and_an_audit_entry()
    {
        var api = _world.Start();
        await api.Book(await api.Equipment(), await api.Customer());
        Assert.Equal("1", _world.Scalar("SELECT COUNT(*) FROM Reminders"));
        Assert.Equal("1", _world.Scalar("SELECT COUNT(*) FROM AuditEntries WHERE Action = 'rental.booked'"));
    }

    private static async Task Direct(Instance api, int equipment, int customer, CancellationToken token)
    {
        using var scope = api.Services.CreateScope();
        await scope.ServiceProvider.GetRequiredService<IRentalService>().BookAsync(
            new BookRentalRequest(customer, equipment, 1, new DateOnly(2024, 5, 6), new DateOnly(2024, 5, 8)),
            new StaffMember("s", StaffRole.BackOffice, null), token);
    }
}
