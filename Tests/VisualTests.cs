using ReadMyLips;

public class VisualTests
{
    [Fact]
    public void AudioTrackIsExcludedByDefault()
    {
        var dir = Directory.CreateTempSubdirectory();
        string At(string file) => Path.Combine(dir.FullName, file);
        try
        {
            Lab.Run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25", "-f", "lavfi", "-i", "sine=frequency=400", "-t", "1", At("clip.mp4"));
            var clip = Lab.Probe(At("clip.mp4"));
            Assert.True(clip.Audio);
            Lab.Prepare(clip, new(0, .8), dir.FullName);
            Assert.False(Lab.Probe(At("visual.mp4")).Audio);
            Assert.Empty(dir.GetFiles("*.wav"));
        }
        finally { dir.Delete(true); }
    }

    [Fact]
    public void UnclearRetainsOriginalAndChoicesStayBounded()
    {
        LipWord[] words = [new("a",1,["a"],3,null),new("blue",3,["blue","new"],2,-1),
                         new("boat",8,["boat","coat"],1,1)];
        Assert.Equal("a blue coat", VisualReview.Join(words));
        Assert.Equal("boat", (words[2] with { Choice = 99 }).Selected);
    }

    [Fact]
    public void GreenRequiresCropAgreementAndTokenStrength()
    {
        var word = new LipWord("we", 10, ["we"], 3, null, .85);
        Assert.True(word.Strong);
        Assert.False((word with { Votes = 2 }).Strong);
        Assert.False((word with { Strength = .84 }).Strong);
    }

    [Fact]
    public void SubtitleCuesClearDuringGaps()
    {
        LipWord[] words = [new("the", 15, ["the"], 3, null), new("book", 22, ["book"], 2, null),
            new("next", 80, ["next"], 3, null)];
        Assert.Empty(VisualReview.Cue(words, 0));
        Assert.Equal("the book", VisualReview.Join(VisualReview.Cue(words, .8)));
        Assert.Empty(VisualReview.Cue(words, 2));
        Assert.Equal("next", VisualReview.Join(VisualReview.Cue(words, 3.2)));
        Assert.Empty(VisualReview.Cue(words, 5));
    }
}
