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
        "frozen" => "Still image",
        "lost" => "Tracking lost",
        "uncertain" => "View uncertain",
        _ => "Mouth unclear"
    };
}

public record PlayerReading(LipWord[] Words, MouthSample[] Samples)
{
    public static readonly PlayerReading Empty = new([], []);

    public MouthSample? At(int frame) =>
        frame >= 0 && frame / PlaybackClock.SampleFrames < Samples.Length ? Samples[frame / PlaybackClock.SampleFrames] : null;

    public LipWord[] Cue(double seconds)
    {
        if (Samples.Length == 0) return VisualReview.Cue(Words, seconds);
        int frame = PlaybackClock.Frame(seconds);
        if (At(frame)?.CanRead != true) return [];
        var cue = VisualReview.Cue(Words, seconds);
        if (cue.Length == 0) return cue;

        // Tracking can bridge a weak sample. Keep caption and voice anchors
        // on the current side of it so a phrase cannot be spoken twice.
        int start = frame / PlaybackClock.SampleFrames, end = start + 1;
        while (start > 0 && Samples[start - 1].CanRead) start--;
        while (end < Samples.Length && Samples[end].CanRead) end++;
        int first = 0, last = cue.Length;
        while (first < last && cue[first].Frame < start * PlaybackClock.SampleFrames) first++;
        while (last > first && cue[last - 1].Frame >= end * PlaybackClock.SampleFrames) last--;
        return first == 0 && last == cue.Length ? cue : cue[first..last];
    }
}
