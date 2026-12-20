using ReadMyLips;

public class RuntimeTests : IDisposable
{
    readonly DirectoryInfo temp = Directory.CreateTempSubdirectory();

    [Fact]
    public void SameVersionUpgradeRestoresMissingAndChangedWorkers()
    {
        string path = Path.Combine(temp.FullName, "workers", "video_clock.py");
        WorkerPayload.Refresh(temp.FullName, typeof(RuntimeTests).Assembly);
        var expected = File.ReadAllBytes(path);
        Assert.NotEmpty(expected);
        File.WriteAllText(path, "outdated");
        WorkerPayload.Refresh(temp.FullName, typeof(RuntimeTests).Assembly);
        Assert.Equal(expected, File.ReadAllBytes(path));
        var written = File.GetLastWriteTimeUtc(path);
        WorkerPayload.Refresh(temp.FullName, typeof(RuntimeTests).Assembly);
        Assert.Equal(written, File.GetLastWriteTimeUtc(path));
    }

    [Fact]
    public async Task CancellationStopsRunningPreparation()
    {
        using var cancel = new CancellationTokenSource();
        var started = Path.Combine(temp.FullName, "started");
        var task = Task.Run(() => Lab.Run(cancel.Token, "python3", "-c",
            "import pathlib,sys,time; pathlib.Path(sys.argv[1]).touch(); time.sleep(30)", started));
        try
        {
            Assert.True(SpinWait.SpinUntil(() => File.Exists(started), TimeSpan.FromSeconds(5)));
            cancel.Cancel();
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() => task.WaitAsync(TimeSpan.FromSeconds(5)));
        }
        finally { cancel.Cancel(); }
    }

    [Fact]
    public void RevoiceHasNoPlanForHiddenOrUnsupportedAnchors()
    {
        var reading = new PlayerReading([new("hidden", 2, ["hidden"], 1, null),
            new("unsupported", 7, ["unsupported"], 3, null)], [new("front", []), new("unclear", [])]);
        Assert.Empty(VoiceSpan.Plan(reading, 0, 10));
    }

    [Fact]
    public void FractionalTimesStayOnTheSameFrameAcrossChunks()
    {
        for (int i = 0; i < PlaybackClock.WindowFrames; i++)
        {
            double time = 1200 + i / (double)PlaybackClock.Fps;
            Assert.Equal(i, PlaybackClock.Frame(time - 1200));
            Assert.Equal(i, PlaybackClock.Frame(PlaybackClock.Midpoint(i)));
        }
    }

    public void Dispose() => temp.Delete(true);
}
