using System.Diagnostics;
using System.Text.Json;

namespace ReadMyLips;

// Only one model and one outstanding request per player. Drop an interrupted
// process so a late response can never be consumed by a subsequent clip.
public sealed class PlayerWorker(string python, string script, TimeSpan? idle = null) : IDisposable
{
    readonly SemaphoreSlim gate = new(1);
    readonly CancellationTokenSource lifetime = new();
    Process? process;
    Timer? expiry;
    int generation;

    Process Start()
    {
        var info = new ProcessStartInfo(python)
        {
            ArgumentList = { script, "--serve" },
            UseShellExecute = false, RedirectStandardInput = true, RedirectStandardOutput = true
        };
        return Process.Start(info) ?? throw new IOException("Cannot start the visual reader.");
    }

    void Stop()
    {
        expiry?.Dispose();
        expiry = null;
        if (process == null) return;
        using var old = process;
        process = null;
        try { if (!old.HasExited) old.Kill(true); }
        catch (InvalidOperationException) { }
    }

    void Expire(int ticket)
    {
        if (!gate.Wait(0)) return;
        try { if (ticket == generation) Stop(); }
        finally { gate.Release(); }
    }

    public async Task<LipWord[]> ReadAsync(string video, (double X, double Y)? area = null, CancellationToken cancel = default)
    {
        using var request = CancellationTokenSource.CreateLinkedTokenSource(cancel, lifetime.Token);
        await gate.WaitAsync(request.Token).ConfigureAwait(false);
        try
        {
            var ticket = ++generation;
            expiry?.Dispose();
            if (process?.HasExited == true) Stop();
            process ??= Start();
            request.CancelAfter(TimeSpan.FromMinutes(5));
            double[]? focus = area is { } point ? [point.X, point.Y] : null;
            var json = JsonSerializer.Serialize(new { video, focus });
            await process.StandardInput.WriteLineAsync(json.AsMemory(), request.Token).ConfigureAwait(false);
            var line = await process.StandardOutput.ReadLineAsync(request.Token).ConfigureAwait(false)
                ?? throw new IOException("The visual reader stopped.");
            LipWord[] words;
            if (line.StartsWith('{'))
            {
                using var error = JsonDocument.Parse(line);
                var message = error.RootElement.GetProperty("error").GetString();
                if (message?.StartsWith("Multiple prominent faces", StringComparison.Ordinal) != true)
                    throw new InvalidDataException(message);
                words = [];
            }
            else words = VisualReview.Parse(line);
            expiry = new Timer(_ => Expire(ticket), null, idle ?? TimeSpan.FromSeconds(60), Timeout.InfiniteTimeSpan);
            return words;
        }
        catch { Stop(); throw; }
        finally { gate.Release(); }
    }

    public void Dispose()
    {
        lifetime.Cancel();
        gate.Wait();
        try { Stop(); }
        finally { gate.Release(); }
    }
}
