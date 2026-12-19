using System.Text.Json;

namespace ReadMyLips;

public record LipWord(string Word, int Frame, string[] Options, int Votes, int? Choice, double Strength = 0)
{
    public bool Strong => Votes == 3 && Strength >= .85;
    public string Selected => Choice is >= 0 && Choice < Options.Length ? Options[Choice.Value] : Word;
    public string Display => string.Join(" / ", Options.Select(o => o.Length == 0 ? "∅" : o));
}

public static class VisualReview
{
    public static LipWord[] Inspect(string python, string worker, string video, bool context, bool cubic = false, bool player = false)
    {
        string[] args = player ? [worker, video, "--player"] : cubic ? [worker, video, "--cubic"] : context ? [worker, video, "--review"] : [worker, video];
        var words = JsonSerializer.Deserialize<LipWord[]>(Lab.Run(python, args)) ?? throw new InvalidDataException("No evidence returned.");
        if (words.Any(w => w.Strength is < 0 or > 1.001 || w.Options.Length == 0 || w.Options[0] != w.Word || w.Votes is < 1 or > 3 ||
                        w.Choice is < -1 || w.Choice >= w.Options.Length))
            throw new InvalidDataException("Invalid review choice.");
        return words;
    }
    // Frame peaks are approximate. Keep a phrase together and clear long silences.
    public static LipWord[] Cue(LipWord[] words, double seconds)
    {
        double frame = seconds * 25;
        for (int first = 0; first < words.Length;)
        {
            int end = first + 1;
            while (end < words.Length && end - first < 7 && words[end].Frame - words[end - 1].Frame < 24 &&
                   words[end].Frame - words[first].Frame < 65) end++;
            if (frame < words[first].Frame - 6) break;
            if (frame < words[end - 1].Frame + 22 && (end == words.Length || frame < words[end].Frame - 6))
                return words[first..end];
            first = end;
        }
        return [];
    }

    public static string Join(IEnumerable<LipWord> words) => string.Join(" ", words.Select(w => w.Selected).Where(s => s.Length > 0));
}
