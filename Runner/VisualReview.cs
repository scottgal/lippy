using System.Text.Json;

namespace ReadMyLips;

public record LipWord(string Word, int Frame, string[] Options, int Votes, int? Choice, double Strength = 0, int RegionStart = 0, int RegionEnd = int.MaxValue, int Speaker = 0)
{
    public bool Strong => Votes == 3 && Strength >= .85;
    public string Selected => Choice is >= 0 && Choice < Options.Length ? Options[Choice.Value] : Word;
    public string Display => string.Join(" / ", Options.Select(o => o.Length == 0 ? "∅" : o));
}

public static class VisualReview
{
    public static LipWord[] Inspect(string python, string worker, string video, bool context, bool cubic = false, bool player = false, (double X, double Y)? focus = null)
    {
        string[] args = player ? [worker, video, "--player"] : cubic ? [worker, video, "--cubic"] : context ? [worker, video, "--review"] : [worker, video];
        if (player && focus is { } area)
            args = [worker, video, "--focus", FormattableString.Invariant($"{area.X}"), FormattableString.Invariant($"{area.Y}")];
        return Parse(Lab.Run(python, args));
    }

    internal static LipWord[] Parse(string json)
    {
        var words = JsonSerializer.Deserialize<LipWord[]>(json) ?? throw new InvalidDataException("No evidence returned.");
        return Validate(words);
    }

    internal static LipWord[] Validate(LipWord[] words)
    {
        if (words.Any(w => w.Speaker < 0 || w.Frame < 0 || w.RegionStart < 0 || w.RegionEnd <= w.RegionStart || w.Strength is < 0 or > 1.001 || w.Options.Length == 0 || w.Options[0] != w.Word || w.Votes is < 1 or > 3 ||
                        w.Choice is < -1 || w.Choice >= w.Options.Length))
            throw new InvalidDataException("Invalid review choice.");
        return words;
    }
    // Frame peaks are approximate. Keep a phrase together and clear long silences.
    public static LipWord[] Cue(LipWord[] words, double seconds)
    {
        int frame = PlaybackClock.Frame(seconds);
        for (int first = 0; first < words.Length;)
        {
            int end = first + 1;
            while (end < words.Length && words[end].Speaker == words[first].Speaker && words[end].RegionStart == words[first].RegionStart && end - first < 7 && words[end].Frame - words[end - 1].Frame < 24 &&
                   words[end].Frame - words[first].Frame < 65) end++;
            if (frame < Math.Max(words[first].RegionStart, words[first].Frame - 6)) break;
            if (frame < Math.Min(words[first].RegionEnd, words[end - 1].Frame + 22) &&
                (end == words.Length || frame < Math.Max(words[end].RegionStart, words[end].Frame - 6)))
                return words[first..end];
            first = end;
        }
        return [];
    }

    public static string Join(IEnumerable<LipWord> words) => string.Join(" ", words.Select(w => w.Selected).Where(s => s.Length > 0));
}
