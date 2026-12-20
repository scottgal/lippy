using ReadMyLips;

public class VoiceTests
{
    [Fact]
    public void SpeechUsesVisualWordsAndLeavesHiddenGuessesSilent()
    {
        PlayerReading reading = new([
            new("in", 5, ["in", "on"], 2, 1, Speaker: 3),
            new("invented", 13, ["invented", "suggested"], 1, 1, Speaker: 3),
            new("Friday", 21, ["Friday"], 3, null, Speaker: 3)], []);
        Assert.Equal([new VoiceSpan(300,311,"in",3), new VoiceSpan(319,330,"Friday",3)],
            VoiceSpan.Plan(reading, 300, 30).ToArray());
    }

    [Fact]
    public void UnsupportedIntervalsStaySilent()
    {
        PlayerReading reading = new([new("hello", 2, ["hello"], 3, null, Speaker: 1)],
            [new("front", []), new("profile", []), new("unclear", [])]);
        Assert.Equal(new VoiceSpan(0,5,"hello",1), Assert.Single(VoiceSpan.Plan(reading,0,15)));
        Assert.Empty(VoiceSpan.Plan(PlayerReading.Empty,0,300));
    }

    [Fact]
    public void RecurringSpeakerReusesFirstVoice()
    {
        PlayerReading reading = new([
            new("hello", 5, ["hello"], 3, null, Speaker: 0),
            new("hi", 22, ["hi"], 3, null, Speaker: 1),
            new("again", 40, ["again"], 3, null, Speaker: 0)], []);
        Assert.Equal([0, 1, 0], VoiceSpan.Plan(reading, 0, 60).Select(v => v.Voice).ToArray());
    }
}
