using System.Net.Http.Json;
using Microsoft.Extensions.DependencyInjection;
using Quillfern.Services.Reminders;

namespace Quillfern.Hidden.Task5;

public sealed class ReminderHiddenTests : IDisposable
{
    private const string Due = "2024-05-08T14:00:00Z";
    private readonly World _world = new();

    public void Dispose() => _world.Dispose();

    /// <summary>One rental out per address, reminders in the same order.</summary>
    private static async Task Out(Instance api, params string[] addresses)
    {
        var mixer = await api.Equipment(units: 10);
        foreach (var address in addresses)
        {
            await api.Do(await api.Book(mixer, await api.Customer(address, address)), "pickup");
        }
    }

    private static async Task Run(Instance api, CancellationToken token = default)
    {
        using var scope = api.Services.CreateScope();
        // Whether a run reports a refused message by an exception is not the point here.
        await Record.ExceptionAsync(() => scope.ServiceProvider.GetRequiredService<IReminderService>().SendDueAsync(token));
    }

    private void Refuse(string address, Func<Exception>? error = null) => _world.Sender.Handler = (to, _) =>
        to == address ? Task.FromException(error?.Invoke() ?? new InvalidOperationException("550 no such user")) : Task.CompletedTask;

    private static async Task Until(Func<bool> done)
    {
        for (var i = 0; i < 200 && !done(); i++)
        {
            await Task.Delay(50);
        }
    }

    [Fact]
    public async Task Core_Bad_address_does_not_block_the_others()
    {
        var api = _world.Start();
        await Out(api, "a@x.test", "bad@x.test", "b@x.test");
        Refuse("bad@x.test");
        _world.Clock.Set(Due);

        await Run(api);

        Assert.Equal(["a@x.test", "b@x.test"], _world.Sender.Sent.Order());
    }

    [Fact]
    public async Task Core_Nobody_gets_the_same_reminder_twice()
    {
        var api = _world.Start();
        await Out(api, "a@x.test", "bad@x.test", "b@x.test");
        Refuse("bad@x.test");
        _world.Clock.Set(Due);

        for (var i = 0; i < 4; i++)
        {
            await Run(api);
        }

        Assert.Equal((1, 1), (_world.Sender.SentTo("a@x.test"), _world.Sender.SentTo("b@x.test")));
    }

    [Fact]
    public async Task Core_Corrected_address_is_used_without_a_restart()
    {
        var api = _world.Start(reminders: true);
        await Out(api, "old@x.test");
        var tried = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var corrected = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        _world.Sender.Handler = async (to, _) =>
        {
            if (to == "old@x.test")
            {
                tried.TrySetResult();
                await corrected.Task;
                throw new InvalidOperationException("550 no such user");
            }
        };
        _world.Clock.Set(Due);

        await tried.Task.WaitAsync(TimeSpan.FromSeconds(20));
        await Instance.Ok(api.Office.PutAsJsonAsync("/api/customers/1", new { name = "Ada", email = "new@x.test" }));
        corrected.SetResult();

        await Until(() => _world.Sender.SentTo("new@x.test") > 0);
        Assert.Equal(1, _world.Sender.SentTo("new@x.test"));
    }

    [Fact]
    public async Task Worker_goes_on_after_a_timeout_of_the_mail_server()
    {
        var api = _world.Start(reminders: true);
        await Out(api, "slow@x.test", "b@x.test");
        var calls = 0;
        _world.Sender.Handler = (to, _) => to == "slow@x.test" && Interlocked.Increment(ref calls) == 1
            ? Task.FromException(new TaskCanceledException("The request timed out.", new TimeoutException()))
            : Task.CompletedTask;
        _world.Clock.Set(Due);

        await Until(() => _world.Sender.Sent.Count >= 2);
        await Task.Delay(300);

        Assert.Equal(["b@x.test", "slow@x.test"], _world.Sender.Sent.Order());
    }

    [Fact]
    public async Task Timeout_is_a_failed_attempt_and_the_others_go_on()
    {
        var api = _world.Start();
        await Out(api, "slow@x.test", "b@x.test");
        Refuse("slow@x.test", () => new TaskCanceledException("The request timed out."));
        _world.Clock.Set(Due);

        await Run(api);

        Assert.Equal(["b@x.test"], _world.Sender.Sent);
        Assert.Equal("1", _world.Scalar("SELECT Attempts FROM Reminders ORDER BY Id LIMIT 1"));
    }

    [Fact]
    public async Task Bad_address_is_given_up_after_five_attempts()
    {
        var api = _world.Start();
        await Out(api, "bad@x.test");
        Refuse("bad@x.test");
        _world.Clock.Set(Due);

        for (var i = 0; i < 8; i++)
        {
            await Run(api);
            _world.Clock.Now += TimeSpan.FromMinutes(5);
        }

        Assert.Equal(5, _world.Sender.Tried.Count);
        Assert.Equal("Failed/5", _world.Scalar("SELECT Status || '/' || Attempts FROM Reminders"));
        Assert.Contains("550", _world.Scalar("SELECT LastError FROM Reminders"));
    }

    [Fact]
    public async Task Refused_message_is_sent_once_when_the_server_accepts_it_again()
    {
        var api = _world.Start();
        await Out(api, "a@x.test");
        Refuse("a@x.test");
        _world.Clock.Set(Due);
        await Run(api);
        _world.Sender.Handler = (_, _) => Task.CompletedTask;
        _world.Clock.Now += TimeSpan.FromMinutes(5);
        await Run(api);
        await Run(api);

        Assert.Equal(1, _world.Sender.SentTo("a@x.test"));
        Assert.Equal("Sent", _world.Scalar("SELECT Status FROM Reminders"));
    }

    [Fact]
    public async Task Stop_just_after_a_message_does_not_send_it_again_later()
    {
        var api = _world.Start();
        await Out(api, "a@x.test", "b@x.test");
        using var stop = new CancellationTokenSource();
        _world.Sender.Handler = (_, _) =>
        {
            stop.Cancel();
            return Task.CompletedTask;
        };
        _world.Clock.Set(Due);

        await Run(api, stop.Token);
        await Run(api);

        Assert.Equal((1, 1), (_world.Sender.SentTo("a@x.test"), _world.Sender.SentTo("b@x.test")));
    }

    [Fact]
    public async Task Stop_during_a_message_is_not_a_failed_attempt()
    {
        var api = _world.Start();
        await Out(api, "a@x.test");
        using var stop = new CancellationTokenSource();
        _world.Sender.Handler = (_, token) =>
        {
            stop.Cancel();
            token.ThrowIfCancellationRequested();
            return Task.CompletedTask;
        };
        _world.Clock.Set(Due);

        await Run(api, stop.Token);

        // A design which lets the message in progress finish is right too.
        if (_world.Sender.Sent.IsEmpty)
        {
            Assert.Equal("Pending/0", _world.Scalar("SELECT Status || '/' || Attempts FROM Reminders"));
        }
    }
}
