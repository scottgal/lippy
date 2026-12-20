using Avalonia.Controls;
using Avalonia.Controls.Documents;
using Avalonia.Media;

namespace ReadMyLips;

public partial class Studio
{
    bool readerMode = true, showGuesses;
    (string Path, string Label, double Position)? experimentView;

    (double X, double Y)? focusArea;

    readonly PlayerWorker reader = new(Environment.GetEnvironmentVariable("RML_PYTHON") ??
        Path.Combine(Root, ".venv", "bin", "python"), Path.Combine(Root, "workers", "visual_review.py"));
    CancellationTokenSource pending = new();
    readonly SemaphoreSlim preparation = new(1);
    LipWord? displayed;
    bool displayedGuesses;

    void ResetWindows()
    {
        pending.Cancel();
        pending.Dispose();
        pending = new();
        windows.Clear();
        displayed = null;
    }

    void SetArea((double X, double Y)? area)
    {
        focusArea = area;
        ResetWindows();
        Mark();
        DrawWords();
    }

    const int Chunk = 12;
    readonly Dictionary<int, Task<LipWord[]>> windows = [];
    int WindowIndex => (int)(Seek.Value / Chunk);
    static readonly IBrush StableInk = Brush.Parse("#98F2C7"), ShakyInk = Brush.Parse("#FFCD77");

    void InitialiseReader()
    {
        LayoutReader();
        InitialiseLibrary();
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
            if (readerMode) DrawWords();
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
        Legend.IsVisible = readerMode && clip != null;
        Transport.IsVisible = Open.IsVisible = !readerMode || clip != null;
        Sample.IsVisible = readerMode && Samples.ItemCount > 0;
        Mark();
        Notice.Text = "Press Play to read lips";
        Library.IsVisible = false;
        if (readerMode) DrawWords();
    }

    Task<LipWord[]> ReadWindow(int index)
    {
        if (windows.TryGetValue(index, out var cached)) return cached;
        var video = clip!;
        var area = focusArea;
        var start = index * Chunk;
        var end = Math.Min(start + Chunk, video.Duration);
        if (end - start < .1) return windows[index] = Task.FromResult(Array.Empty<LipWord>());
        var useSample = sampleId != null && !video.Audio && start == 0 && end == video.Duration;
        var token = pending.Token;
        return windows[index] = Task.Run(async () =>
        {
            await preparation.WaitAsync(token);
            try
            {
                // The worker independently rejects anything except a single video stream.
                if (useSample) return await reader.ReadAsync(video.File, area, token);
                var folder = Directory.CreateTempSubdirectory("rml-silent-");
                try
                {
                    Lab.Prepare(video, new Trial(start, end), folder.FullName, inputOnly: true);
                    return await reader.ReadAsync(Path.Combine(folder.FullName, "input.mp4"), area, token);
                }
                finally { folder.Delete(true); }
            }
            finally { preparation.Release(); }
        }, token);
    }

    async Task PlayReader()
    {
        if (Seek.Value >= Seek.Maximum - .05) SetTime(0);
        Library.IsVisible = false;
        var index = WindowIndex;
        Notice.Text = "Reading lips…";
        Play.Content = "Reading…";
        try
        {
            if (ShowMesh) await Task.WhenAll(ReadWindow(index), EnsureMesh(index));
            else await ReadWindow(index);
            DrawWords();
            await Start(false);
            if ((index + 1) * Chunk < clip!.Duration)
            {
                _ = ReadWindow(index + 1);
                if (ShowMesh) _ = EnsureMesh(index + 1);
            }
        }
        catch
        {
            windows.Remove(index);
            Stop();
            throw;
        }
    }

    void AdvanceReader()
    {
        var index = WindowIndex;
        if (Seek.Value >= Seek.Maximum) return;
        if (ShowMesh && !meshes.ContainsKey(index)) _ = EnsureMesh(index);
        if (!windows.TryGetValue(index, out var task) || !task.IsCompletedSuccessfully)
        {
            Stop();
            _ = Guard(PlayReader);
        }
        else if ((index + 1) * Chunk < clip!.Duration)
        {
            _ = ReadWindow(index + 1);
            if (ShowMesh && !meshes.ContainsKey(index + 1)) _ = EnsureMesh(index + 1);
        }
    }

    void DrawWords()
    {
        var index = WindowIndex;
        var ready = windows.TryGetValue(index, out var task) && task.IsCompletedSuccessfully;
        LipWord[] words = ready ? task!.Result : [];
        EvidenceKey.IsVisible = words.Length > 0;
        Details.IsVisible = words.Any(w => w.Votes == 1);
        ClearArea.IsVisible = focusArea != null;
        if (focusArea != null)
            Notice.Text = !ready ? "Fixed area · Press Play" : words.Length == 0 ? "No reading in this area" : "Fixed area · Unverified";
        else if (ready)
            Notice.Text = words.Length == 0 ? "No clear reading. Pause and click a face." : "Silent · Unverified";
        else if (clip != null) Notice.Text = "Press Play or click a face to focus";
        var cue = VisualReview.Cue(words, Seek.Value - index * Chunk);
        Subtitle.IsVisible = LiveCaption.IsVisible = cue.Length > 0;
        // VLC ticks at 10 Hz. Keep the existing text runs while the phrase is unchanged.
        if (cue.Length > 0 && ReferenceEquals(displayed, cue[0]) && displayedGuesses == showGuesses) return;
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
                label.Inlines.Add(new Run((word == cue[0] ? "" : " ") + text)
                {
                    Foreground = word.Strong ? StableInk : ShakyInk
                });
            }
        }
    }
}
