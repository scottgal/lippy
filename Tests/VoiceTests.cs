using ReadMyLips;

public class VoiceTests
{
    [Fact]
    public void SpeechUsesSelectedWordsAndLeavesHiddenGuessesSilent()
    {
        PlayerReading reading = new([
            new("in", 5, ["in", "on"], 2, 1),
            new("invented", 13, ["invented"], 1, null),
            new("Friday", 21, ["Friday"], 3, null)], []);
        Assert.Equal([new VoiceSpan(300,311,"on",3), new VoiceSpan(319,330,"Friday",3)],
            VoiceSpan.Plan(reading, 300, 30, 3).ToArray());
    }

    [Fact]
    public void UnsupportedIntervalsStaySilent()
    {
        PlayerReading reading = new([new("hello", 2, ["hello"], 3, null)],
            [new("front", []), new("profile", []), new("unclear", [])]);
        Assert.Equal(new VoiceSpan(0,5,"hello",1), Assert.Single(VoiceSpan.Plan(reading,0,15,1)));
        Assert.Empty(VoiceSpan.Plan(PlayerReading.Empty,0,300,0));
    }
}
