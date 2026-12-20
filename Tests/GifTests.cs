using ReadMyLips;

public class GifTests : IDisposable
{
    readonly DirectoryInfo dir = Directory.CreateTempSubdirectory();
    string At(string name) => Path.Combine(dir.FullName, name);
    public void Dispose() => dir.Delete(true);

    [Fact]
    public void LoopingOddSizedGifBecomesOneSilentSeekableCycle()
    {
        var source = At("odd test.GIF");
        Lab.Run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=129x95:rate=10:duration=1",
            "-loop", "0", "-final_delay", "40", source);
        var clip = GifInput.Open(source, dir.FullName);
        Assert.Equal(source, clip.OriginalGif);
        Assert.False(clip.Audio);
        Assert.InRange(clip.Duration, 1.27, 1.33);
        Lab.Frame(clip.File, 1.2, At("frame.png"));
        Assert.True(File.Exists(At("frame.png")));
        Lab.Prepare(clip, new(0, 1), dir.FullName);
        Assert.False(Lab.Probe(At("input.mp4")).Audio);
    }

    [Fact]
    public void InvalidStaticAndHugeInputsLeaveNoPartialVideo()
    {
        var file = At("invalid.gif");
        File.WriteAllText(file, "invalid");
        Assert.Throws<GifException>(() => GifInput.Open(file, dir.FullName));
        File.WriteAllBytes(file, [.. "GIF89a"u8, 255,255,255,255]);
        Assert.Throws<GifException>(() => GifInput.Open(file, dir.FullName));
        Lab.Run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:size=40x40", "-frames:v", "1", file);
        Assert.Throws<GifException>(() => GifInput.Open(file, dir.FullName));
        Assert.Empty(dir.GetFiles("*.mp4"));
    }
}
