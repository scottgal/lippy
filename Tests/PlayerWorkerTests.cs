using ReadMyLips;

public class PlayerWorkerTests : IDisposable
{
    readonly DirectoryInfo dir = Directory.CreateTempSubdirectory();
    PlayerWorker Worker(int idleMs = 60000)
    {
        string script = Path.Combine(dir.FullName, "fake reader.py");
        File.WriteAllText(script, """
            import json, sys, time
            for i,line in enumerate(sys.stdin):
                data = json.loads(line)
                word = data["video"]
                if word == "hang": time.sleep(30)
                if word == "crash": sys.exit(2)
                if word == "ambiguous":
                    print('{"error":"Multiple prominent faces."}',flush=True)
                    continue
                print(json.dumps([dict(Word=word,Frame=i,Options=[word],Votes=1)]), flush=True)
            """);
        return new("python3", script, TimeSpan.FromMilliseconds(idleMs));
    }

    public void Dispose() => dir.Delete(true);

    [Fact]
    public async Task SerializesRequestsAndRecoversAfterExit()
    {
        using var worker = Worker();
        var results = await Task.WhenAll(worker.ReadAsync("first"), worker.ReadAsync("second"));
        Assert.Equal("first", results[0][0].Word);
        Assert.Equal("second", results[1][0].Word);
        Assert.Equal(1, results[1][0].Frame);
        Assert.Empty(await worker.ReadAsync("ambiguous"));
        await Assert.ThrowsAsync<IOException>(() => worker.ReadAsync("crash"));
        Assert.Equal(0, (await worker.ReadAsync("again"))[0].Frame);
    }

    [Fact]
    public async Task CancellationCannotLeakResultsToTheNextClip()
    {
        using var worker = Worker();
        await worker.ReadAsync("start");
        using var cancel = new CancellationTokenSource(150);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => worker.ReadAsync("hang", cancel: cancel.Token));
        Assert.Equal("next", (await worker.ReadAsync("next"))[0].Word);
    }

    [Fact]
    public async Task IdleModelIsReleased()
    {
        using var worker = Worker(75);
        await worker.ReadAsync("start");
        await Task.Delay(500);
        Assert.Equal(0, (await worker.ReadAsync("new"))[0].Frame);
    }
}
