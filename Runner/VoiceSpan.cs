namespace ReadMyLips;

// All times are absolute frame offsets on the 25 Hz subtitle clock.
public record VoiceSpan(int Start, int End, string Text, int Voice)
{
    public static IEnumerable<VoiceSpan> Plan(PlayerReading reading, int offset, int frames, int voice)
    {
        if (voice is < 0 or >= 8) throw new ArgumentOutOfRangeException(nameof(voice));
        LipWord[] previous = [];
        int start = 0;
        for (int frame = 0; frame <= frames; frame++)
        {
            var cue = frame == frames ? [] : reading.Cue((frame + .5) / 25);
            if (ReferenceEquals(previous.FirstOrDefault(), cue.FirstOrDefault())) continue;
            // Split at hidden words so the voice cannot join fragments into a new phrase.
            for (int i = 0; i < previous.Length;)
            {
                if (previous[i].Votes < 2) { i++; continue; }
                int first = i++;
                while (i < previous.Length && previous[i].Votes >= 2) i++;
                int from = first == 0 ? start : Math.Max(start, previous[first].Frame - 2);
                int to = i == previous.Length ? frame : Math.Min(frame, previous[i].Frame - 2);
                var text = VisualReview.Join(previous[first..i]).Trim();
                if (to > from && text.Length > 0)
                    yield return new(offset + from, offset + to, text, voice);
            }
            previous = cue;
            start = frame;
        }
    }
}
