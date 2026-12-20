using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.Data.Sqlite;
using Whisper.net;

namespace ReadMyLips;

public record Clip(string File, double Duration, bool Audio, string? OriginalGif = null);
public record Trial(double Start, double End, double X = .5, double Y = .5, double Zoom = 1,
    int Width = 0, int Fps = 0, int Hz = 0, string Restoration = "None", string Control = "None", bool CompareAudio = false);
public record Reading(string Source, string Text, long Milliseconds, string? Decoder = null, LipWord[]? Evidence = null);
public record ErrorRates(double? Wer, double? Cer, bool FalseSpeech);
public static class Lab
{
    public static string Run(string tool, params string[] args) => Run(CancellationToken.None, tool, args);

    public static string Run(CancellationToken cancel, string tool, params string[] args)
    {
        cancel.ThrowIfCancellationRequested();
        var info = new ProcessStartInfo(tool) { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
        foreach (var arg in args) info.ArgumentList.Add(arg);
        using var p = Process.Start(info)!;
        using var registration = cancel.Register(() =>
        {
            try { if (!p.HasExited) p.Kill(entireProcessTree: true); }
            catch (InvalidOperationException) { }
        });
        var output = p.StandardOutput.ReadToEndAsync();
        var error = p.StandardError.ReadToEndAsync();
        if (!p.WaitForExit(300000))
        {
            p.Kill(true);
            throw new TimeoutException(tool);
        }
        Task.WaitAll(output, error);
        cancel.ThrowIfCancellationRequested();
        if (p.ExitCode != 0) throw new Exception($"{tool} failed. {error.Result.Trim()}");
        return output.Result;
    }

    public static Clip Probe(string file)
    {
        file = Path.GetFullPath(file);
        using var doc = JsonDocument.Parse(Run("ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", file));
        var types = doc.RootElement.GetProperty("streams").EnumerateArray().Select(s => s.GetProperty("codec_type").GetString()).ToArray();
        var seconds = double.Parse(doc.RootElement.GetProperty("format").GetProperty("duration").GetString()!, CultureInfo.InvariantCulture);
        if (!types.Contains("video") || !double.IsFinite(seconds) || seconds <= 0) throw new Exception("Choose a video with a known duration.");
        return new(file, seconds, types.Contains("audio"));
    }

    static string N(double value) => value.ToString("0.######", CultureInfo.InvariantCulture);
    public static void Frame(string file, double at, string target) =>
        Run("ffmpeg", "-v", "error", "-y", "-ss", N(at), "-i", file, "-frames:v", "1", "-vf", "scale=960:640:force_original_aspect_ratio=decrease,setsar=1", target);

    public static void Prepare(Clip clip, Trial t, string dir, bool inputOnly = false, CancellationToken cancel = default)
    {
        if (t.Start < 0 || t.End > clip.Duration + .001 || t.End - t.Start is < .1 or > 30.001 || t.Zoom < 1)
            throw new ArgumentException("Select between 0.1 and 30 seconds.");
        Directory.CreateDirectory(dir);
        string PathFor(string name) => Path.Combine(dir, name);
        string[] input = ["-v", "error", "-y", "-ss", N(t.Start), "-t", N(t.End - t.Start), "-i", clip.File];
        var filters = new List<string>{
            $"crop=trunc(iw/{N(t.Zoom)}/2)*2:trunc(ih/{N(t.Zoom)}/2)*2:iw*{N(t.X)}-ow/2:ih*{N(t.Y)}-oh/2"};
        if (t.Width > 0) filters.Add($"scale={t.Width}:-2:flags=area");
        if (t.Fps > 0) filters.Add($"fps={t.Fps}");
        if (t.Control == "Reverse video") filters.Add("reverse");
        if (t.Control == "Freeze video") filters.Add("loop=loop=-1:size=1:start=0");
        bool audio = t.CompareAudio && clip.Audio && t.Control != "Silent" && t.Control != "No evidence";
        if (t.Control == "No evidence") return;
        Run(cancel, "ffmpeg", [..input,"-map","0:v:0","-an","-map_metadata","-1","-vf",string.Join(',',filters),
            "-t",N(t.End-t.Start),"-pix_fmt","yuv420p","-c:v","libx264","-crf","14",PathFor("input.mp4")]);
        if (inputOnly) return;
        if (audio)
            Run("ffmpeg", [.. input, "-vn", "-map_metadata", "-1", "-ac", "1", "-ar", t.Hz == 0 ? "16000" : N(t.Hz), PathFor("input.wav")]);
        var vf = t.Restoration switch
        {
            "Bicubic" => "scale=iw*2:ih*2:flags=bicubic",
            "Sharpen" => "unsharp=5:5:1",
            _ => null
        };
        if (vf != null)
            Run("ffmpeg", "-v", "error", "-y", "-i", PathFor("input.mp4"), "-vf", vf, "-crf", "14", PathFor("visual.mp4"));
        else File.Copy(PathFor("input.mp4"), PathFor("visual.mp4"), true);
        if (audio)
            Run("ffmpeg", "-v", "error", "-y", "-i", PathFor("input.wav"), "-af", t.Restoration == "Denoise" ? "afftdn" : "anull", "-ar", "16000", PathFor("audio.wav"));
    }

    public static WhisperProcessor Decoder(WhisperFactory factory, bool beam)
    {
        var builder = factory.CreateBuilder().WithLanguage("en");
        if (beam) builder.WithBeamSearchSamplingStrategy();
        return builder.Build();
    }
    public static async Task<Reading> Listen(string model, string wave, bool beam = false)
    {
        var clock = Stopwatch.StartNew();
        using var factory = WhisperFactory.FromPath(model);
        using var processor = Decoder(factory, beam);
        using var stream = File.OpenRead(wave);
        var words = new List<string>();
        await foreach (var s in processor.ProcessAsync(stream)) words.Add(s.Text.Trim());
        return new("Whisper", string.Join(' ', words).Trim(), clock.ElapsedMilliseconds, Path.GetFileName(model) + (beam ? " / beam" : " / default"));
    }

    public static Reading Watch(string script, string video, string? python = null)
    {
        var clock = Stopwatch.StartNew();
        var text = Run(python ?? Environment.GetEnvironmentVariable("RML_PYTHON") ?? "python3", script, video).Trim();
        return new("Visual", text, clock.ElapsedMilliseconds, Path.GetFileName(script));
    }

    public static string[] Words(string s) => Regex.Matches(s.ToLowerInvariant(), @"[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*")
        .Select(m => m.Value.Replace('’', '\'')).ToArray();
    static double? Rate<T>(T[] a, T[] b)
    {
        if (a.Length == 0) return null;
        var row = Enumerable.Range(0, b.Length + 1).ToArray();
        foreach (var x in a)
        {
            int prev = row[0]++;
            for (int j = 1; j <= b.Length; j++)
            {
                var old = row[j];
                row[j] = Equals(x, b[j - 1]) ? prev : 1 + Math.Min(prev, Math.Min(old, row[j - 1]));
                prev = old;
            }
        }
        return (double)row[^1] / a.Length;
    }
    public static ErrorRates Score(string truth, string guess)
    {
        var a = Words(truth);
        var b = Words(guess);
        return new(Rate(a, b), Rate(string.Concat(a).ToCharArray(), string.Concat(b).ToCharArray()), a.Length == 0 && b.Length > 0);
    }
}

public class Journal(string file)
{
    void Write(string sql, string id, object payload)
    {
        using var db = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = file }.ToString());
        db.Open();
        using var c = db.CreateCommand();
        c.CommandText = """
            CREATE TABLE IF NOT EXISTS predictions(id TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, payload TEXT);
            CREATE TABLE IF NOT EXISTS scores(id TEXT PRIMARY KEY REFERENCES predictions(id), payload TEXT);
            """ + sql;
        c.Parameters.AddWithValue("$id", id);
        c.Parameters.AddWithValue("$json", JsonSerializer.Serialize(payload));
        c.ExecuteNonQuery();
    }
    public void Commit(string id, Clip clip, Trial trial, IEnumerable<Reading> evidence, string guess, SpeakerMap? speakers = null) =>
        Write("INSERT INTO predictions(id,payload) VALUES($id,$json)", id, new { clip = clip.OriginalGif == null ? clip : clip with { File = clip.OriginalGif }, trial, evidence, guess, speakers });
    public void Record(string id, ErrorRates rates, Dictionary<string, ErrorRates>? comparisons = null) => Write("INSERT INTO scores VALUES($id,$json)", id, new { rates, comparisons });
}
