using ReadMyLips;

public class VisibilityTests
{
    static readonly LipWord Word = new("hello", 3, ["hello"], 3, null);

    [Theory]
    [InlineData("profile")]
    [InlineData("unclear")]
    [InlineData("lost")]
    [InlineData("multiple")]
    [InlineData("unknown")]
    public void CaptionStopsAtFirstUnsupportedSample(string state)
    {
        var reading = new PlayerReading([Word], [new("front", []), new(state, [])]);
        Assert.Single(reading.Cue(.16));
        Assert.Empty(reading.Cue(.20));
        Assert.Empty(reading.Cue(.40));
    }

    [Fact]
    public void OriginalReaderStillDisplaysCaptionsWithoutSamples()
    {
        Assert.Single(new PlayerReading([Word], []).Cue(.20));
    }
}
