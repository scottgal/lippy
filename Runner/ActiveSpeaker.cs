using System.Diagnostics;
using System.Text.Json;

namespace ReadMyLips;

public record FaceScore(int Face, double Score, double Sync, double Motion);
public record FaceMatch(int? Face, string Reason, FaceScore[] Candidates, string? Side = null)
{
    public string Display => Face is int n ? $"Face {n}" : $"Unassigned · {Reason}";
}
public record FaceAnalysis(long Milliseconds, FaceMatch[] Matches)
{
    public string Model { get; } = "Light-ASD AVA ed38c23 + MediaPipe";
    public static FaceAnalysis Run(string python, string worker, string dir, Turn[] turns)
    {
        var clock = Stopwatch.StartNew();
        string At(string name) => Path.Combine(dir, name);
        // Only anonymous intervals, never transcript text or reference paths.
        File.WriteAllText(At("intervals.json"), JsonSerializer.Serialize(turns.Select(t => new { t.Start, t.End, t.Speakers })));
        Lab.Run("ffmpeg", "-v", "error", "-y", "-i", At("visual.mp4"), "-an", "-vf", "fps=25,scale='min(1280,iw)':-2",
                "-crf", "14", At("faces.mp4"));
        var json = Lab.Run(python, worker, At("faces.mp4"), At("audio.wav"), At("intervals.json"), At("active.mp4"));
        var matches = JsonSerializer.Deserialize<FaceMatch[]>(json);
        if (matches == null || matches.Length != turns.Length) throw new InvalidDataException("Missing face results.");
        return new(clock.ElapsedMilliseconds, matches);
    }
}
