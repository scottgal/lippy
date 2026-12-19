using Avalonia.Controls;
using Avalonia.Media;
using Avalonia.Platform.Storage;

namespace ReadMyLips;

public partial class Studio
{
    SpeakerMap? speakers;
    readonly string[] palette = ["#C3AAFF", "#8BE2D0", "#FFBC83", "#91BFFF", "#E4F68A", "#FF99D0"];
    double LocalTime => current == clip?.File ? Seek.Value - (trial?.Start ?? 0) : Seek.Value;

    void InitialiseSpeakers()
    {
        Options(CountHint, "Auto", "1", "2", "3", "4", "5", "6", "7", "8");
        ToolTip.SetTip(CountHint, "Expected speaker count. Auto estimates it from the prepared audio.");
        MatchFaces.Click += async (_, _) => await Guard(IdentifyFaces);
        Diarize.Click += async (_, _) => await Guard(FindSpeakers);
        Timeline.SizeChanged += (_, _) => DrawTimeline();
        Turns.SelectionChanged += (_, _) =>
        {
            if (Turns.SelectedItem is not Turn turn || trial == null) return;
            Stop();
            Seek.Value = turn.Start + (current == clip?.File ? trial.Start : 0);
            ShowFaceEvidence();
            FocusTurn.IsEnabled = turn.End - turn.Start >= .1;
            TurnText.Text = turn.Text switch
            {
                null when turn.End - turn.Start < .45 => "Too short for independent transcription.",
                null when turn.Speakers.Length > 1 => "Simultaneous voices. Words cannot be assigned to one speaker.",
                null => "Turn times are relative to this clip. Voice numbers apply only within this trial.",
                "" => "Whisper abstained.",
                _ => (turn.Speakers.Length > 1 ? "Shared audio · " : "") + turn.Text
            };
            ToolTip.SetTip(TurnText, TurnText.Text);
        };
        FocusTurn.Click += async (_, _) => await Guard(async () =>
        {
            if (Turns.SelectedItem is not Turn turn || trial == null) return;
            var start = trial.Start;
            From.Value = (decimal)(start + turn.Start);
            To.Value = (decimal)(start + turn.End);
            await NewTrial();
            Status.Text = "Turn selected in the source. Check the crop and prepare a fresh trial.";
        });
        ExportTurns.Click += async (_, _) => await Guard(async () =>
        {
            var file = await StorageProvider.SaveFilePickerAsync(new FilePickerSaveOptions
            {
                Title = "Save voice captions against the source video",
                DefaultExtension = "srt",
                SuggestedFileName = Path.GetFileNameWithoutExtension(clip!.File) + ".voices.srt",
                FileTypeChoices = [new("SubRip subtitles") { Patterns = ["*.srt"] }]
            });
            if (file?.TryGetLocalPath() is not string path) return;
            if (!Path.GetExtension(path).Equals(".srt", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Choose a .srt file.");
            await File.WriteAllTextAsync(path, speakers!.Subtitles(trial!.Start));
            Status.Text = "Saved speaker subtitles using source-video timestamps.";
        });
        ByTurn.Click += async (_, _) => await Guard(async () =>
        {
            Stop();
            var model = await WhisperPath();
            if (model == null) return;
            Status.Text = "Transcribing individual turns with Whisper…";
            var beam = AudioModel.SelectedIndex == 2;
            var updated = await Task.Run(() => speakers!.Transcribe(model, FileAt("audio.wav"), beam));
            var selected = Turns.SelectedIndex;
            speakers = updated;
            ExportTurns.IsEnabled = updated.Turns.Any(t => !string.IsNullOrWhiteSpace(t.Text));
            ByTurn.IsEnabled = false;
            Turns.ItemsSource = updated.Turns;
            Turns.SelectedIndex = Math.Max(0, selected);
            AddReading(new("Turns", string.Join(' ', updated.Turns.Select(t => t.Text).Where(t => !string.IsNullOrWhiteSpace(t))), updated.TranscriptionMs!.Value, Path.GetFileName(model) + (beam ? " / beam" : " / default")));
            Status.Text = "Select a turn to inspect its words. The combined reading excludes speaker labels.";
        });
    }

    async Task<string?> WhisperPath()
    {
        if (AudioModel.SelectedIndex == 3) return await Pick("Choose local Whisper model", "*.bin");
        var local = Path.Combine(Root, "models", AudioModel.SelectedIndex is 1 or 2 ? "ggml-base.en.bin" : "ggml-tiny.en.bin");
        return Environment.GetEnvironmentVariable("RML_WHISPER") ??
            (File.Exists(local) ? local : await Pick("Choose local Whisper model", "*.bin"));
    }

    async Task FindSpeakers()
    {
        Stop();
        Status.Text = "Finding speaker changes in the prepared audio…";
        var python = Environment.GetEnvironmentVariable("RML_DIARIZE_PYTHON") ?? Path.Combine(Root, ".venv", "bin", "python");
        var length = trial!.End - trial.Start;
        int count = Number(CountHint);
        speakers = await Task.Run(() => SpeakerMap.Analyse(python, Path.Combine(Root, "workers", "diarize.py"), FileAt("audio.wav"), length, count));
        var turns = speakers.Turns;
        Diarize.IsEnabled = CountHint.IsEnabled = false;
        if (turns.Length == 0) { Status.Text = "No speech detected in this trial."; return; }
        var voices = turns.SelectMany(t => t.Speakers).Distinct().Count();
        Summary.Text = $"{voices} {(voices == 1 ? "VOICE" : "VOICES")}   /   {turns.Length} INTERVALS   /   {speakers.Milliseconds} ms";
        MatchFaces.IsEnabled = true;
        TurnPanel.IsVisible = true;
        ByTurn.IsEnabled = turns.Any(t => t.End - t.Start >= .45);
        Turns.ItemsSource = turns;
        Turns.SelectedIndex = 0;
        DrawTimeline();
        UpdateActive();
        Status.Text = "Select a coloured interval to seek. Pink marks overlap. Clusters are estimates, independent of face tracking.";
    }

    async Task IdentifyFaces()
    {
        Stop();
        if (speakers == null) return;
        if (speakers.Faces == null)
        {
            Status.Text = "Tracking faces and checking lip motion against the prepared audio…";
            var python = Environment.GetEnvironmentVariable("RML_ACTIVE_PYTHON") ?? Path.Combine(Root, ".venv", "bin", "python");
            var faces = await Task.Run(() => FaceAnalysis.Run(python, Path.Combine(Root, "workers", "active.py"), dir, speakers.Turns));
            speakers = speakers with { Faces = faces };
            MatchFaces.Content = "Show active faces";
        }
        await ShowClip(FileAt("active.mp4"), "ACTIVE FACES", Turns.SelectedItem is Turn t ? t.Start : 0);
        ShowFaceEvidence();
        var count = speakers.Faces!.Matches.Count(m => m.Face.HasValue);
        Status.Text = $"{count} of {speakers.Turns.Length} intervals matched. Green indicates a likely speaker. Face numbers are temporary tracks.";
    }

    void ShowFaceEvidence()
    {
        if (speakers?.Faces == null || Turns.SelectedIndex < 0) return;
        var result = speakers.Faces.Matches[Turns.SelectedIndex];
        FaceInfo.Text = result.Display + string.Concat(result.Candidates.Select(c => $"\nF{c.Face}   ASD {c.Score:F2}    Sync {c.Sync:F2}    Lip {c.Motion:F2}"));
        FaceInfo.IsVisible = true;
        ToolTip.SetTip(FaceInfo, "Raw model score, advantage over shifted audio, and mouth opening correlation. These are not probabilities.");
    }

    void UpdateActive()
    {
        if (readerMode) return;
        if (speakers == null) return;
        var at = LocalTime;
        var active = speakers.Turns.FirstOrDefault(t => t.Start <= at && t.End > at);
        var match = active != null ? speakers.Faces?.Matches[Array.IndexOf(speakers.Turns, active)] : null;
        Active.Text = active == null ? "—" : active.Label + (match == null ? "" : match.Face is int n ? $"  ·  Face {n}" : "  ·  Unassigned");
        if (timer.IsEnabled && speakers.TranscriptionMs != null)
        {
            LiveCaption.Text = active?.Text is { Length: > 0 } text ? $"{active.Label}   ·   {text}" : "";
            LiveCaption.IsVisible = LiveCaption.Text.Length > 0;
        }
    }

    void DrawTimeline()
    {
        Timeline.Children.Clear();
        if (speakers == null || trial == null || Timeline.Bounds.Width <= 0) return;
        var scale = Timeline.Bounds.Width / (trial.End - trial.Start);
        foreach (var t in speakers.Turns)
        {
            var color = t.Speakers.Length > 1 ? "#FF6C93" : palette[(t.Speakers[0] - 1) % palette.Length];
            var block = new Border { Background = Brush.Parse(color), Height = 22, Width = Math.Max(1, (t.End - t.Start) * scale - 1), CornerRadius = new(4) };
            if (block.Width >= 35) block.Child = new TextBlock { Text = t.Speakers.Length > 1 ? "Mix" : $"V{t.Speakers[0]}", Foreground = Brushes.Black, HorizontalAlignment = Avalonia.Layout.HorizontalAlignment.Center, VerticalAlignment = Avalonia.Layout.VerticalAlignment.Center };
            ToolTip.SetTip(block, t.ToString());
            block.PointerPressed += (_, _) =>
            {
                if (ReferenceEquals(Turns.SelectedItem, t)) { Stop(); Seek.Value = t.Start + (current == clip?.File ? trial.Start : 0); }
                else Turns.SelectedItem = t;
            };
            Canvas.SetLeft(block, t.Start * scale);
            Timeline.Children.Add(block);
        }
    }
}
