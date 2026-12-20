namespace ReadMyLips;

public record MouthSample(string State, byte[][] Images)
{
    public bool CanRead => State is "front" or "angled";
    public string Label => State switch
    {
        "front" => "Front view",
        "angled" => "Angled view",
        "profile" => "Side view",
        "away" => "Turned away",
        "small" => "Mouth too small",
        "multiple" => "Multiple faces",
        "lost" => "Tracking lost",
        "uncertain" => "View uncertain",
        _ => "Mouth unclear"
    };
}

public record PlayerReading(LipWord[] Words, MouthSample[] Samples)
{
    public static readonly PlayerReading Empty = new([], []);

    public MouthSample? At(int frame) =>
        frame >= 0 && frame / 5 < Samples.Length ? Samples[frame / 5] : null;

    public LipWord[] Cue(double seconds)
    {
        if (Samples.Length > 0 && At((int)(seconds * 25))?.CanRead != true) return [];
        return VisualReview.Cue(Words, seconds);
    }
}
