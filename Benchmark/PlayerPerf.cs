using System.Diagnostics;
using System.Text.Json;
using ReadMyLips;

static class PlayerPerf
{
    public static async Task Run(string root, string[] files)
    {
        if (files.Length == 0) throw new ArgumentException("Supply local video or GIF paths.");
        using var temp = new Scratch();
        var python = Environment.GetEnvironmentVariable("RML_PYTHON") ?? Path.Combine(root, ".venv/bin/python");
        var script = Path.Combine(root, "workers/visual_review.py");
        using var worker = new PlayerWorker(python, script);
        var adaptive = PlayerWorker.AdaptiveAvailable(root);
        Console.WriteLine($"Visibility checks {(adaptive ? "enabled" : "disabled")}. Timing silent preparation and visual reading.");
        var clips = files.Select(path => GifInput.Open(path, temp.Dir)).ToArray();
        var input = Path.Combine(temp.Dir, "input.mp4");
        // Load the persistent worker once, outside the comparison.
        Lab.Prepare(clips[0], new Trial(0, Math.Min(12, clips[0].Duration)), temp.Dir, inputOnly: true);
        await worker.InspectAsync(input, null, adaptive);
        var samples = new List<(double Cold, double Reused)>();
        for (int pass = 0; pass < 3; pass++)
        foreach (var clip in clips)
        {
            var trial = new Trial(0, Math.Min(12, clip.Duration));
            async Task<(double Ms, byte[] Result)> Measure(bool reuse)
            {
                var watch = Stopwatch.StartNew();
                Lab.Prepare(clip, trial, temp.Dir, inputOnly: true);
                using var fresh = reuse ? null : new PlayerWorker(python, script);
                var reading = await (fresh ?? worker).InspectAsync(input, null, adaptive);
                watch.Stop();
                return (watch.Elapsed.TotalMilliseconds, JsonSerializer.SerializeToUtf8Bytes(reading));
            }
            var first = await Measure(pass % 2 == 1);
            var second = await Measure(pass % 2 == 0);
            if (!first.Result.AsSpan().SequenceEqual(second.Result))
                throw new InvalidDataException($"Player output changed on {Path.GetFileName(clip.File)}, pass {pass + 1}.");
            var (cold, reused) = pass % 2 == 0 ? (first.Ms, second.Ms) : (second.Ms, first.Ms);
            samples.Add((cold, reused));
            Console.WriteLine($"pass {pass+1} {trial.End:F2}s fresh {cold:F0} ms reused {reused:F0} ms");
        }
        Console.WriteLine($"{samples.Count} identical results. Total fresh {samples.Sum(s=>s.Cold):F0} ms, reused {samples.Sum(s=>s.Reused):F0} ms.");
    }

    sealed class Scratch : IDisposable
    {
        public readonly string Dir = Directory.CreateTempSubdirectory().FullName;
        public void Dispose() => Directory.Delete(Dir, true);
    }
}
