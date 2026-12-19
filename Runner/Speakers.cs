using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using Whisper.net;

namespace ReadMyLips;

public record Detection(double Start, double End, int Speaker);
public record Turn(double Start, double End, int[] Speakers, string? Text = null)
{
    public string Label => Speakers.Length == 1 ? $"Voice {Speakers[0]}" : $"Overlap {string.Join(" + ", Speakers)}";
    public override string ToString() => $"{Start:0.00} – {End:0.00} s    {Label}";
}

public record SpeakerMap(int Requested, long Milliseconds, Turn[] Turns, long? TranscriptionMs = null, FaceAnalysis? Faces = null)
{
    public const string Pipeline = "pyannote-3.0 / WeSpeaker ResNet34 / sherpa-onnx 2.0.4";
    public string Model { get; } = Pipeline;

    public static SpeakerMap Analyse(string python, string worker, string audio, double length, int count)
    {
        var clock = Stopwatch.StartNew();
        var json = Lab.Run(python, worker, audio, count.ToString(CultureInfo.InvariantCulture));
        var detections = JsonSerializer.Deserialize<Detection[]>(json) ?? throw new InvalidDataException("Missing speaker results");
        return new(count, clock.ElapsedMilliseconds, Partition(detections, length));
    }

    // Sweep all boundaries. Never double-count words or arbitrarily pick one voice in a mixture.
    public static Turn[] Partition(IEnumerable<Detection> input, double duration)
    {
        var segments = input.Where(s => s.End > s.Start && s.Start < duration && s.End > 0)
            .Select(s => s with { Start = Math.Max(0, s.Start), End = Math.Min(duration, s.End) })
            .OrderBy(s => s.Start).ToArray();
        var ids = segments.Select(s => s.Speaker).Distinct().Select((id, i) => (id, i)).ToDictionary(p => p.id, p => p.i + 1);
        var cuts = segments.SelectMany(s => new[] { s.Start, s.End }).Distinct().Order().ToArray();
        var result = new List<Turn>();
        for (int i = 1; i < cuts.Length; i++)
        {
            double a = cuts[i - 1], b = cuts[i];
            var active = segments.Where(s => s.Start < b && s.End > a).Select(s => ids[s.Speaker]).Distinct().Order().ToArray();
            if (active.Length == 0) continue;
            if (result.Count > 0 && result[^1].End == a && result[^1].Speakers.SequenceEqual(active))
                result[^1] = result[^1] with { End = b };
            else result.Add(new(a, b, active));
        }
        return result.ToArray();
    }

    public string Subtitles(double sourceOffset)
    {
        static string Stamp(double seconds)
        {
            var t = TimeSpan.FromMilliseconds(Math.Round(seconds * 1000));
            return FormattableString.Invariant($"{(int)t.TotalHours:00}:{t.Minutes:00}:{t.Seconds:00},{t.Milliseconds:000}");
        }
        return string.Concat(Turns.Where(t => !string.IsNullOrWhiteSpace(t.Text))
            .Select((t, i) => $"{i + 1}\n{Stamp(t.Start + sourceOffset)} --> {Stamp(t.End + sourceOffset)}\n[{t.Label}] {t.Text}\n\n"));
    }

    public async Task<SpeakerMap> Transcribe(string model, string audio, bool beam = false)
    {
        var clock = Stopwatch.StartNew();
        using var factory = WhisperFactory.FromPath(model);
        var spoken = new List<Turn>();
        var target = Path.Combine(Path.GetDirectoryName(audio)!, "turn.wav");
        try
        {
            foreach (var turn in Turns)
            {
                if (turn.End - turn.Start < .45) { spoken.Add(turn); continue; }
                Lab.Run("ffmpeg", "-v", "error", "-y", "-ss", turn.Start.ToString(CultureInfo.InvariantCulture),
                    "-i", audio, "-t", (turn.End - turn.Start).ToString(CultureInfo.InvariantCulture), target);
                using var processor = Lab.Decoder(factory, beam);
                using var stream = File.OpenRead(target);
                var words = new List<string>();
                await foreach (var s in processor.ProcessAsync(stream)) words.Add(s.Text.Trim());
                spoken.Add(turn with { Text = string.Join(' ', words).Trim() });
            }
        }
        finally { File.Delete(target); }
        return this with { Turns = spoken.ToArray(), TranscriptionMs = clock.ElapsedMilliseconds };
    }
}
