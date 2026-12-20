using ReadMyLips;

public class VisibilityTests
{
    static readonly LipWord Word = new("hello", 3, ["hello"], 3, null);

    [Theory]
    [InlineData("frozen")]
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
    public void FrozenIntervalSeparatesCaptionsAndVoices()
    {
        var reading = new PlayerReading([
            Word with { RegionEnd = 5 },
            new("again", 22, ["again"], 3, null, RegionStart: 20, RegionEnd: 25)
        ], [new("front", []), new("frozen", []), new("frozen", []), new("frozen", []), new("front", [])]);
        Assert.Equal("Still image", reading.At(10)?.Label);
        Assert.Equal("hello", Assert.Single(reading.Cue(.1)).Word);
        Assert.Empty(reading.Cue(.5));
        Assert.Equal("again", Assert.Single(reading.Cue(.9)).Word);
        Assert.Equal([new VoiceSpan(0, 5, "hello", 0), new VoiceSpan(20, 25, "again", 0)],
            VoiceSpan.Plan(reading, 0, 25).ToArray());
    }

    [Fact]
    public void BridgedTrackDoesNotRepeatSpeechAcrossUnclearSample()
    {
        var reading = new PlayerReading([
            Word,
            new("hidden", 7, ["hidden"], 3, null),
            new("again", 12, ["again"], 3, null)
        ], [new("front", []), new("unclear", []), new("front", [])]);
        Assert.Equal("hello", Assert.Single(reading.Cue(.1)).Word);
        Assert.Empty(reading.Cue(.3));
        Assert.Equal("again", Assert.Single(reading.Cue(.5)).Word);
        Assert.Equal([new VoiceSpan(0, 5, "hello", 0), new VoiceSpan(10, 15, "again", 0)],
            VoiceSpan.Plan(reading, 0, 15).ToArray());
    }

    [Fact]
    public void OriginalReaderStillDisplaysCaptionsWithoutSamples()
    {
        Assert.Single(new PlayerReading([Word], []).Cue(.20));
    }
}
