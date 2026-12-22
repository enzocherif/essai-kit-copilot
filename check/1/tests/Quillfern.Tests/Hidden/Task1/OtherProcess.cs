using System.Diagnostics;
using System.Net;
using System.Net.Http.Json;
using System.Net.Sockets;

namespace Quillfern.Hidden.Task1;

/// <summary>The API in a process of its own, as the second instance in production.</summary>
internal sealed class OtherProcess : IDisposable
{
    private readonly Process _process;
    private readonly HttpClient _client;

    private OtherProcess(Process process, HttpClient client) => (_process, _client) = (process, client);

    public static async Task<OtherProcess> StartAsync(string connection)
    {
        var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var url = $"http://127.0.0.1:{((IPEndPoint)listener.LocalEndpoint).Port}";
        listener.Stop();

        var start = new ProcessStartInfo("dotnet") { WorkingDirectory = AppContext.BaseDirectory, UseShellExecute = false };
        start.ArgumentList.Add(Path.Combine(AppContext.BaseDirectory, "Quillfern.Api.dll"));
        start.ArgumentList.Add("--urls=" + url);
        start.ArgumentList.Add("--ConnectionStrings:Main=" + connection);
        start.ArgumentList.Add("--Reminders:Enabled=false");
        var client = new HttpClient { BaseAddress = new Uri(url) };
        client.DefaultRequestHeaders.Add("X-Staff-Id", "other");
        client.DefaultRequestHeaders.Add("X-Staff-Role", "backoffice");
        var other = new OtherProcess(Process.Start(start)!, client);

        for (var i = 0; ; i++)
        {
            try
            {
                (await client.GetAsync("/api/depots")).EnsureSuccessStatusCode();
                return other;
            }
            catch (HttpRequestException) when (i < 150)
            {
                await Task.Delay(200);
            }
        }
    }

    public async Task<int> TryBook(int equipment, int customer) =>
        (int)(await _client.PostAsJsonAsync("/api/rentals", new
        {
            customerId = customer, equipmentId = equipment, quantity = 1, startDate = "2024-05-06", endDate = "2024-05-08"
        })).StatusCode;

    public void Dispose()
    {
        _client.Dispose();
        _process.Kill();
        _process.WaitForExit();
        _process.Dispose();
    }
}
