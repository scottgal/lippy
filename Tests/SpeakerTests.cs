using ReadMyLips;

public class SpeakerTests
{
    [Fact]
    public void ReturningVoiceRetainsItsLabelAndGapsStaySilent()
    {
        var turns = SpeakerMap.Partition([new(4, 6, 9), new(-1, 1, 9), new(1.5, 3, 2)], 5);
        Assert.Equal(3, turns.Length);
        Assert.Equal(0, turns[0].Start);
        Assert.Equal(1, turns[0].End);
        Assert.Equal(1.5, turns[1].Start);
        Assert.Equal(5, turns[2].End);
        Assert.Equal("Voice 1", turns[0].Label); Assert.Equal("Voice 2", turns[1].Label); Assert.Equal(turns[0].Label, turns[2].Label);
    }

    [Fact]
    public void ConcurrentVoicesHaveOneSharedInterval()
    {
        var turns = SpeakerMap.Partition([new(0, 4, 8), new(2, 6, 19), new(2, 3, 19)], 6);
        Assert.Equal(3, turns.Length);
        Assert.Equal("Overlap 1 + 2", turns[1].Label);
        Assert.Equal(2, turns[1].Start);
        Assert.Equal(4, turns[1].End);
        Assert.Equal(6, turns.Sum(t => t.End - t.Start));
    }

    [Fact]
    public void CaptionsUseSourceOffsetAndSkipAbstentions()
    {
        var map = new SpeakerMap(0, 10, [new(0, .3, [1]), new(.875, 2, [1, 2], "Hello"), new(3, 4, [2], "")]);
        Assert.Equal("1\n00:01:00,125 --> 00:01:01,250\n[Overlap 1 + 2] Hello\n\n", map.Subtitles(59.25));
    }

    [Fact]
    public void EmptyAndOutsideIntervalsAreIgnored()
    {
        Assert.Empty(SpeakerMap.Partition([], 3));
        Assert.Empty(SpeakerMap.Partition([new(3, 4, 1), new(-5, -1, 2), new(2, 2, 3)], 3));
    }
}
