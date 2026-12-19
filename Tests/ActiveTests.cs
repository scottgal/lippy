using ReadMyLips;

public class ActiveTests
{
    [Fact]
    public void MatchingAndAbstentionAreDistinct()
    {
        var result = new FaceMatch(null, "overlap", []);
        Assert.Contains("Unassigned", result.Display);
        Assert.Equal("Face 2", new FaceMatch(2, "matched", [new(2, 1, .6, .4)]).Display);
    }

    [Fact]
    public void ProfileKeepsProcessingChoicesSeparate()
    {
        var baseline = new Profile("base", false);
        var searched = baseline with { Beam = true };
        Assert.NotEqual(baseline, searched);
        Assert.NotEqual(searched.ToString(), (baseline with { Pad = true }).ToString());
    }
}
