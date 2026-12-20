using Avalonia.Controls;
using Avalonia.Controls.Documents;
using Avalonia.Media;

namespace ReadMyLips;

public partial class Studio
{
    bool readerMode = true, showGuesses, magnify, optionsOpen;
    readonly bool lab = Environment.GetEnvironmentVariable("RML_LAB") == "1";
    Task processing = Task.CompletedTask;

    void ShowOptions()
    {
        Legend.IsVisible = readerMode && clip != null && optionsOpen;
        More.IsVisible = !lab && readerMode && clip != null;
        Experiment.IsVisible = lab;
        More.Content = optionsOpen ? "Done" : "•••";
    }
    readonly bool adaptive = PlayerWorker.AdaptiveAvailable(Root);
    bool ShowDetail => readerMode && adaptive && magnify;

    void ShowMouth(MouthInset inset, double seconds)
    {
        var index = (int)(seconds / Chunk);
        var frame = PlaybackClock.Frame(seconds - index * Chunk);
        var task = windows.GetValueOrDefault(index);
        var sample = ShowDetail && task is { IsCompletedSuccessfully: true }
            ? task.Result.At(frame) : null;
        if (sample != null && cropFiles.TryGetValue(index, out var path))
        {
            if (cachedPath != path)
            {
                try
                {
                    using var input = new BinaryReader(File.OpenRead(path));
                    cachedCrops = task!.Result.Samples.Select(_ =>
                        Enumerable.Range(0, input.ReadByte()).Select(_ => input.ReadBytes(input.ReadInt32())).ToArray()).ToArray();
                    cachedPath = path;
                }
                catch (IOException) { inset.Show(null); return; }
            }
            sample = sample with { Images = cachedCrops[frame / PlaybackClock.SampleFrames] };
        }
        inset.Show(sample, frame);
    }

    (string Path, string Label, double Position)? experimentView;

    (double X, double Y)? focusArea;

    readonly PlayerWorker reader = new(Environment.GetEnvironmentVariable("RML_PYTHON") ??
        Path.Combine(Root, ".venv", "bin", "python"), Path.Combine(Root, "workers", "visual_review.py"));
    CancellationTokenSource pending = new();
    readonly SemaphoreSlim preparation = new(1);
    LipWord? displayed;
    bool displayedGuesses;

    // Long clips keep only the currently displayed section of thumbnails in memory.
    readonly Dictionary<int, string> cropFiles = [];
    string? cachedPath;
    byte[][][] cachedCrops = [];

    void StoreCrops(int index, PlayerReading reading)
    {
        if (reading.Samples.Length == 0) return;
        var path = Path.Combine(temp, $"mouth-{index}.bin");
        using var output = new BinaryWriter(File.Create(path));
        cropFiles[index] = path;
        for (int i = 0; i < reading.Samples.Length; ++i)
        {
            var sample = reading.Samples[i];
            output.Write((byte)sample.Images.Length);
            foreach (var image in sample.Images)
            {
                output.Write(image.Length);
                output.Write(image);
            }
            reading.Samples[i] = sample with { Images = [] };
        }
    }

    void ResetWindows()
    {
        ClearVoice();
        pending.Cancel();
        pending.Dispose();
        pending = new();
        windows.Clear();
        voiceSpans.Clear();
        foreach (var path in cropFiles.Values)
            try { File.Delete(path); } catch (IOException) { }
        cropFiles.Clear();
        cachedPath = null;
        cachedCrops = [];
        LiveMouth.Show(null);
        StillMouth.Show(null);
        displayed = null;
    }

    void SetArea((double X, double Y)? area)
    {
        focusArea = area;
        ClearArea.IsVisible = area != null;
        ResetWindows();
        Mark();
        BeginReading();
    }

    const int Chunk = PlaybackClock.WindowSeconds;
    readonly Dictionary<int, Task<PlayerReading>> windows = [];
    int WindowIndex => (int)(Seek.Value / Chunk);
    static readonly IBrush StableInk = Brush.Parse("#98F2C7"), ShakyInk = Brush.Parse("#FFCD77");

    void InitialiseReader()
    {
        optionsOpen = lab;
        More.Click += (_, _) => { optionsOpen = !optionsOpen; ShowOptions(); };
        LayoutReader();
        InitialiseLibrary();
        Magnify.IsVisible = adaptive;
        Magnify.Classes.Set("primary", magnify);
        Magnify.Click += (_, _) =>
        {
            magnify = !magnify;
            Magnify.Classes.Set("primary", magnify);
            if (!magnify)
            {
                LiveMouth.Show(null);
                StillMouth.Show(null);
                if (!ShowMesh && !adaptive) meshTimer.Stop();
            }
            else if (timer.IsEnabled) meshTimer.Start();
            else ShowMouth(StillMouth, Seek.Value);
        };
        Details.Click += (_, _) =>
        {
            showGuesses = !showGuesses;
            Details.Content = showGuesses ? "Hide guesses" : "Show guesses";
            DrawWords();
        };
        Experiment.Click += async (_, _) => await Guard(async () =>
        {
            Stop();
            displayed = null;
            StillMesh.Show(null, 0);
            StillMouth.Show(null);
            readerMode = !readerMode;
            Report.IsVisible = false;
            Workbench.IsVisible = Open.IsEnabled = Samples.IsEnabled = true;
            Compare.Content = "Benchmarks";
            LayoutReader();
            if (clip != null && readerMode)
            {
                experimentView = (current, Badge.Text!.Split("  /")[0], Seek.Value);
                TurnPanel.IsVisible = false;
                await ShowClip(clip.File, "SOURCE", current == clip.File ? Seek.Value : trial?.Start ?? 0);
            }
            if (readerMode && clip != null && windows.Count == 0) BeginReading();
            else if (readerMode) DrawWords();
            else
            {
                if (experimentView is { } view)
                {
                    TurnPanel.IsVisible = speakers != null;
                    await ShowClip(view.Path, view.Label, view.Position);
                    if (trial?.Control == "No evidence")
                    {
                        Transport.IsEnabled = false;
                        (Screen.Source as IDisposable)?.Dispose();
                        Screen.Source = null;
                        Badge.Text = "NO EVIDENCE";
                    }
                }
                else if (clip != null) await Preview();
                Mark();
                UpdatePrediction();
            }
        });
    }

    void LayoutReader()
    {
        UpdateClock();
        ReadingBox.IsVisible = !readerMode && trial != null;
        Status.IsVisible = Side.IsVisible = BadgeBox.IsVisible =
            Compare.IsVisible = Reset.IsVisible = !readerMode;
        Samples.IsVisible = !readerMode && Samples.ItemCount > 0;
        Workbench.ColumnDefinitions[1].Width = new(readerMode ? 0 : 355);
        Workbench.ColumnSpacing = readerMode ? 0 : 18;
        Experiment.Content = readerMode ? "Experiments" : "Back to player";
        ShowOptions();
        VoiceState();
        Play.IsEnabled = !readerMode || clip != null && processing.IsCompleted && windows.Count > 0;
        Transport.IsVisible = Open.IsVisible = !readerMode || clip != null;
        Sample.IsVisible = readerMode && Samples.ItemCount > 0 && (lab || clip == null);
        Mark();
        Notice.Text = "";
        Library.IsVisible = false;
        if (readerMode) DrawWords();
    }

    Task<PlayerReading> ReadWindow(int index)
    {
        if (windows.TryGetValue(index, out var cached)) return cached;
        var video = clip!;
        var area = focusArea;
        var start = index * Chunk;
        var end = Math.Min(start + Chunk, video.Duration);
        if (end - start < .1) return windows[index] = Task.FromResult(PlayerReading.Empty);
        var useSample = sampleId != null && !video.Audio && start == 0 && end == video.Duration;
        var token = pending.Token;
        return windows[index] = Task.Run(async () =>
        {
            await preparation.WaitAsync(token);
            try
            {
                // The worker independently rejects anything except a single video stream.
                if (useSample) return await reader.InspectAsync(video.File, area, adaptive, token, context: lab, continuation: index > 0);
                var folder = Directory.CreateTempSubdirectory("rml-silent-");
                try
                {
                    Lab.Prepare(video, new Trial(start, end), folder.FullName, inputOnly: true, cancel: token);
                    return await reader.InspectAsync(Path.Combine(folder.FullName, "input.mp4"), area, adaptive, token, context: lab, continuation: index > 0);
                }
                finally { folder.Delete(true); }
            }
            finally { preparation.Release(); }
        }, token);
    }

    void BeginReading()
    {
        voiceSpans.Clear();
        Voice.IsEnabled = voiceAvailable;
        VoiceState();
        Experiment.IsEnabled = false;
        PlayerError.IsVisible = false;
        Play.IsEnabled = Seek.IsVisible = false;
        Processing.IsVisible = true;
        Details.IsVisible = EvidenceKey.IsVisible = false;
        Notice.Text = "";
        Processing.Value = 0;
        Processing.IsIndeterminate = true;
        Subtitle.IsVisible = false;
        processing = ProcessVideo(pending.Token);
    }

    async Task ProcessVideo(CancellationToken token)
    {
        var count = (int)Math.Ceiling(clip!.Duration / Chunk);
        try
        {
            for (int index = 0; index < count; ++index)
            {
                var reading = await ReadWindow(index);
                if (token.IsCancellationRequested) return;
                if (voiceAvailable)
                {
                    int offset = index * PlaybackClock.WindowFrames;
                    int remaining = PlaybackClock.Count(clip!.Duration) - offset;
                    voiceSpans.AddRange(VoiceSpan.Plan(reading, offset, Math.Min(PlaybackClock.WindowFrames, remaining)));
                }
                if (count > 3) StoreCrops(index, reading);
                Processing.IsIndeterminate = false;
                Processing.Value = 100d * (index + 1) / count;
            }
            DrawWords();
            Play.IsEnabled = true;
            Voice.IsEnabled = voiceAvailable && voiceSpans.Count > 0;
            if (voiceAvailable && !Voice.IsEnabled)
            {
                PlayerError.Text = "No clear speech to revoice.";
                PlayerError.IsVisible = true;
            }
        }
        catch (Exception ex)
        {
            if (token.IsCancellationRequested) return;
            Console.Error.WriteLine(ex);
            Voice.IsEnabled = false;
            PlayerError.Text = "Couldn’t read this video. Try another file.";
            PlayerError.IsVisible = true;
        }
        finally
        {
            if (!token.IsCancellationRequested)
            {
                Experiment.IsEnabled = true;
                Processing.IsVisible = false;
                Seek.IsVisible = true;
            }
        }
    }

    async Task PlayReader()
    {
        await processing;
        if (!Play.IsEnabled) return;
        if (Seek.Value >= Seek.Maximum - .05) SetTime(0);
        Library.IsVisible = false;
        await Start(false);
    }

    void AdvanceReader()
    {
        if (!ShowMesh || Seek.Value >= Seek.Maximum) return;
        var index = WindowIndex;
        if (!meshes.ContainsKey(index)) _ = EnsureMesh(index);
        if ((index + 1) * Chunk < clip!.Duration && !meshes.ContainsKey(index + 1))
            _ = EnsureMesh(index + 1);
    }

    void DrawWords(double? playbackTime = null)
    {
        var time = playbackTime ?? Seek.Value;
        var index = (int)(time / Chunk);
        if (Processing.IsVisible && Processing.Value < 100) return;
        var ready = windows.TryGetValue(index, out var task) && task.IsCompletedSuccessfully;
        var reading = ready ? task!.Result : PlayerReading.Empty;
        var words = reading.Words;
        var seconds = time - index * Chunk;
        var sample = reading.At(PlaybackClock.Frame(seconds));
        if (!timer.IsEnabled) ShowMouth(StillMouth, Seek.Value);
        EvidenceKey.IsVisible = words.Length > 0;
        Details.IsVisible = words.Any(w => w.Votes == 1 || w.Choice > 0);
        ClearArea.IsVisible = focusArea != null;
        Notice.Text = sample?.State == "multiple" ? "Click a face" : "";
        var cue = reading.Cue(seconds);

        Subtitle.IsVisible = LiveCaption.IsVisible = cue.Length > 0;
        // Keep the existing text runs while the phrase is unchanged.
        if (ReferenceEquals(displayed, cue.FirstOrDefault()) && displayedGuesses == showGuesses && (cue.Length > 0 || Caption.Inlines!.Count == 0)) return;
        displayed = cue.FirstOrDefault();
        displayedGuesses = showGuesses;
        foreach (var label in new[] { Caption, LiveCaption })
        {
            label.Inlines!.Clear();
            bool gap = false;
            foreach (var word in cue)
            {
                bool hide = word.Votes == 1 && !showGuesses;
                if (hide && gap) continue;
                gap = hide;
                var text = hide ? "…" : word.Word.ToLowerInvariant();
                if (text == "i" || text.StartsWith("i'") || word == words[0]) text = char.ToUpperInvariant(text[0]) + text[1..];
                // A context suggestion cannot turn a single-crop guess into evidence.
                if (showGuesses && word.Choice > 0)
                    text = $"[{text} / {word.Selected.ToLowerInvariant()}]";
                label.Inlines.Add(new Run((word == cue[0] ? "" : " ") + text)
                {
                    Foreground = word.Strong && word.Choice is not > 0 ? StableInk : ShakyInk
                });
            }
        }
    }
}
