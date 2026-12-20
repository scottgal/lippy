using Avalonia;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Media.Imaging;
using Avalonia.Platform.Storage;
using Avalonia.Threading;
using LibVLCSharp.Shared;
using System.Globalization;

namespace ReadMyLips;

public partial class Studio : Window
{
#if LIPPY_MAC
    static readonly string Root = MacSetup.Root;
#else
    static readonly string Root = Path.GetFullPath("../../../../", AppContext.BaseDirectory);
#endif
    static readonly string SamplesDir = Path.Combine(Root, "data", "samples");
    string? sampleId;
    readonly string temp = Directory.CreateTempSubdirectory("rml-").FullName;
    readonly Lazy<Journal> journal;
    readonly List<Reading> readings = [];
    readonly DispatcherTimer timer = new() { Interval = TimeSpan.FromMilliseconds(100) };
    LibVLC? vlc;
    MediaPlayer? player;
    Task stopped = Task.CompletedTask;
    double playbackStart;
    Clip? clip;
    Trial? trial;
    string current = "", id = "", dir = "", committed = "";
    double x = .5, y = .5;
    int request;
    bool updating;
    string FileAt(string name) => Path.Combine(dir, name);

    public Studio() : this(null) { }

    internal Studio(string? initialVideo)
    {
        InitializeComponent();
        if (lab) { Width = 1190; Height = 820; MinWidth = 970; MinHeight = 690; }
#if LIPPY_MAC
        CompareAudio.IsVisible = ContextReview.IsVisible = false;
#endif
        InitialiseSpeakers();
        InitialiseReport();
        Cubic.Click += async (_, _) => await Guard(() => ReviewSilent(false, cubic: true));
        Review.Click += async (_, _) => await Guard(() => ReviewSilent(false));
        CompareAudio.Click += (_, _) => SetAudioComparison(!AudioOptions.IsVisible);
        ContextReview.Click += async (_, _) => await Guard(() => ReviewSilent(true));
        if (File.Exists(Path.Combine(Root, "models", "visual", "lipread_ctc.int8.onnx")) && Environment.GetEnvironmentVariable("RML_VISUAL") == null)
            Models.Text = "Auto-AVSR · non-commercial research only. Crop to one face. No audio is passed to the lip reader.";
        var home = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "ReadMyLips");
#if DEBUG
        if (Environment.GetEnvironmentVariable("RML_FIXTURE") != null || Environment.GetCommandLineArgs().Contains("--ux-test")) home = temp;
#endif
        journal = new(() =>
        {
            Directory.CreateDirectory(home);
            return new Journal(Path.Combine(home, "trials.sqlite"));
        });
        Options(AudioModel, "Tiny", "Base", "Base + beam", "File…");
        Options(Pixels, "Native", "512", "256", "128", "64", "32", "16", "8");
        Options(Frames, "Native", "60", "30", "25", "15", "10", "5");
        Options(Audio, "16000", "48000", "8000", "4000");
        Options(Restore, "None", "Bicubic", "Sharpen", "Denoise");
        Options(ControlMode, "None", "Silent", "Freeze video", "Reverse video", "No evidence");
        var videos = Path.Combine(SamplesDir, "video");
        if (Directory.Exists(videos))
            Samples.ItemsSource = Directory.GetFiles(videos, "*.mp4").Select(Path.GetFileNameWithoutExtension).Order().ToArray();
        else Samples.IsVisible = false;
        Samples.SelectionChanged += async (_, _) =>
        {
            if (Samples.SelectedItem is string name && name != sampleId)
                await Guard(() => LoadFile(Path.Combine(videos, name + ".mp4"), name));
        };
        InitialiseVoice();
        InitialiseReader();
        InitialiseGuide();
        if (initialVideo != null)
            Opened += async (_, _) => await Guard(() => OpenLocalVideo(initialVideo));
        InitialiseMesh();
        Track.Click += async (_, _) => await Guard(TrackMouth);
        Open.Click += async (_, _) => await Guard(Load);
        DragDrop.SetAllowDrop(StudioPage, true);
        StudioPage.AddHandler(DragDrop.DragOverEvent, (_, e) =>
        {
            e.DragEffects = DropPath(e) == null ? DragDropEffects.None : DragDropEffects.Copy;
            e.Handled = true;
        });
        StudioPage.AddHandler(DragDrop.DropEvent, async (_, e) =>
        {
            if (DropPath(e) is not { } path) return;
            e.Handled = true;
            await Guard(() => OpenLocalVideo(path));
        });
        Choose.Click += async (_, _) => await Guard(Load);
        Reset.Click += async (_, _) => await Guard(NewTrial);
        Build.Click += async (_, _) => await Guard(Prepare);
        Visual.Click += async (_, _) => await Guard(() => Recognise(true));
        Listen.Click += async (_, _) => await Guard(() => Recognise(false));
        Source.Click += async (_, _) => await Guard(() => ShowClip(clip!.File, "SOURCE", trial!.Start));
        Input.Click += async (_, _) => await Guard(() => ShowClip(FileAt("input.mp4"), "DEGRADED"));
        Output.Click += async (_, _) => await Guard(() => ShowClip(FileAt("visual.mp4"), "RESTORED"));
        Play.Click += async (_, _) => await Guard(async () =>
        {
            if (timer.IsEnabled) { Stop(); await Preview(); }
            else if (readerMode) await PlayReader();
            else await Start(false);
        });
        Hear.Click += async (_, _) => await Guard(async () =>
        {
            await ShowClip(clip!.File, "SOURCE", trial!.Start);
            await Start(true);
        });
        Seek.ValueChanged += async (_, _) =>
        {
            if (readerMode && !(updating && adaptive && timer.IsEnabled)) DrawWords();
            UpdateClock();
            UpdateActive();
            if (updating || clip == null) return;
            Stop();
            await Preview();
        };
        ClearArea.Click += async (_, _) => await Guard(async () =>
        {
            if (timer.IsEnabled) { Stop(); await Preview(); }
            SetArea(null);
        });
        Screen.PointerPressed += (_, e) =>
        {
            if (readerMode && (!optionsOpen || Processing.IsVisible)) return;
            if (timer.IsEnabled || (!readerMode && !Settings.IsEnabled) || Screen.Source == null) return;
            var box = ImageBounds();
            var point = e.GetPosition(Screen);
            if (!box.Contains(point)) return;
            if (readerMode)
            {
                SetArea(((point.X - box.X) / box.Width, (point.Y - box.Y) / box.Height));
                return;
            }
            x = (point.X - box.X) / box.Width;
            y = (point.Y - box.Y) / box.Height;
            if (Zoom.Value == 1) Zoom.Value = 2;
            Mark();
        };
        Zoom.ValueChanged += (_, _) => Mark();
        Screen.SizeChanged += (_, _) => Mark();
        Guess.TextChanged += (_, _) => UpdatePrediction();
        Commit.Click += async (_, _) => await Guard(() =>
        {
            committed = Guess.Text?.Trim() ?? "";
            journal.Value.Commit(id, clip!, trial!, readings, committed, speakers);
            Cubic.IsEnabled = ContextReview.IsEnabled = Review.IsEnabled = false;
            Methods.IsVisible = false;
            AudioModel.IsEnabled = false;
            if (speakers?.Faces == null) MatchFaces.IsEnabled = false;
            ByTurn.IsEnabled = Diarize.IsEnabled = CountHint.IsEnabled = false;
            Guess.IsEnabled = Commit.IsEnabled = Visual.IsEnabled = Listen.IsEnabled = Results.IsEnabled = false;
            Hint.Text = string.IsNullOrWhiteSpace(committed) ? "Abstained · no speech prediction committed." : "Prediction committed · edits locked.";
            Reveal.IsEnabled = true;
            Status.Text = FullSample() ? "Prediction locked. Reveal the sample caption for this clip." : "Prediction locked. Choose a UTF-8 text file for this exact segment to score it.";
            return Task.CompletedTask;
        });
        Reveal.Click += async (_, _) => await Guard(async () =>
        {
            string? path = FullSample() ? Path.Combine(SamplesDir, "references", sampleId + ".txt") : null;
#if DEBUG
            if (path == null && Environment.GetEnvironmentVariable("RML_FIXTURE") is string fixture) path = fixture + ".txt";
#endif
            path ??= await Pick("Choose the verified transcript for this selection", "*.txt");
            if (path == null) return;
            var truth = (await File.ReadAllTextAsync(path)).Trim();
            var rates = Lab.Score(truth, committed);
            var comparisons = readings.ToDictionary(r => r.Source, r => Lab.Score(truth, r.Text));
            journal.Value.Record(id, rates, comparisons);
            Score.Text = rates.Wer == null ? (rates.FalseSpeech ? "Silent reference · false speech" : "Silent reference · correct abstention") :
                $"WER {rates.Wer:P1}   /   CER {rates.Cer:P1}   ·   {truth}";
            if (comparisons.Count > 0)
                Score.Text += "\n" + string.Join("   /   ", comparisons.Select(k => $"{k.Key} " + (k.Value.Wer is double w ? $"WER {w:P1}" : k.Value.FalseSpeech ? "false speech" : "silent")));
            Score.IsVisible = true;
            Reveal.IsEnabled = false;
            Hear.IsVisible = clip!.Audio;
            Status.Text = FullSample() ? "Scored against unverified sample captions. Check timing and wording before reuse." : "Scores saved locally. The reference text was not stored.";
        });
        timer.Tick += (_, _) =>
        {
            if (player == null) return;
            if (player.State is VLCState.Ended or VLCState.Error || (!readerMode && current == clip?.File && trial != null && player.Time >= trial.End * 1000))
            {
                Stop();
                Seek.Value = !readerMode && current == clip?.File ? trial?.Start ?? 0 : 0;
                return;
            }
            // VLC initially reports zero while seeking to a requested start time.
            if (readerMode && player.IsPlaying) SyncVoice(player.Time);
            var position = player.Time / 1000d;
            if (position >= playbackStart && position >= Seek.Value)
            {
                SetTime(position);
                if (readerMode) AdvanceReader();
            }
        };
#if DEBUG || LIPPY_MAC
        if (Environment.GetEnvironmentVariable("RML_CAPTION_TEST") is string testPath)
            Opened += async (_, _) =>
            {
                try
                {
                    await LoadFile(testPath, null);
                    await PlayReader();
                    await Task.Delay(1750);
                    if (player!.VoutCount == 0 || !LiveCaption.IsEffectivelyVisible ||
                        LiveCaption.Bounds.Width <= 0 || LiveCaption.Bounds.Height <= 0 || LiveCaption.Inlines!.Count < 1)
                        throw new Exception($"No live subtitles on native video. Bounds {LiveCaption.Bounds}, visible {LiveCaption.IsEffectivelyVisible}");
                    Console.WriteLine($"Live subtitles visible at {player.Time} ms, bounds {LiveCaption.Bounds}");
                }
                catch (Exception ex) { Console.Error.WriteLine(ex); Environment.ExitCode = 1; }
                finally { Close(); }
            };
#endif
#if DEBUG
        if (Environment.GetEnvironmentVariable("RML_VISIBILITY_TEST") is string testClip)
            Opened += async (_, _) =>
            {
                try
                {
                    magnify = true;
                    await LoadFile(testClip, null);
                    await PlayReader();
                    await Task.Delay(1400);
                    if (!LiveMouth.HasImage || !LiveMouth.IsEffectivelyVisible || LiveMouth.Bounds.Width < 190)
                        throw new Exception("No live mouth image");
                    Stop();
                    foreach (var (at, expected) in new[] { (4.2, false), (7.3, true), (1.1, true), (5.2, false) })
                    {
                        SetTime(at);
                        await Preview();
                        if (StillMouth.HasImage != expected || (!expected && Subtitle.IsVisible))
                            throw new Exception($"Incorrect inset or subtitle at {at}");
                        Console.WriteLine($"{at}s: {StillMouth.Caption}, image={StillMouth.HasImage}, cue={Subtitle.IsVisible}");
                    }
                }
                catch (Exception ex) { Console.Error.WriteLine(ex); Environment.ExitCode = 1; }
                finally { Close(); }
            };
        if (Environment.GetEnvironmentVariable("RML_FIXTURE") is string sample)
            Opened += async (_, _) =>
            {
                if (Samples.Items.Contains(sample)) Samples.SelectedItem = sample;
                else { await LoadFile(sample, null); To.Value = 3; }
            };
        if (Environment.GetEnvironmentVariable("RML_PLAYBACK_TEST") is string fixture)
            Opened += async (_, _) =>
            {
                try
                {
                    readerMode = false;
                    LayoutReader();
                    clip = Lab.Probe(fixture);
                    To.Value = 3;
                    await NewTrial();
                    await Start(false);
                    await Task.Delay(1700);
                    if (player!.Time <= 0 || player.VoutCount == 0) throw new Exception($"No video output: {player.State}");
                    Console.WriteLine($"VLC rendered at {player.Time} ms");
                    Stop();
                    await Prepare();
                    await Start(false);
                    await Task.Delay(1400);
                    if (player.Time <= 0 || player.VoutCount == 0) throw new Exception("Restored playback failed");
                    Console.WriteLine($"Processed clip rendered at {player.Time} ms");
                }
                catch (Exception ex) { Console.Error.WriteLine(ex); Environment.ExitCode = 1; }
                finally { Close(); }
            };
#endif
        Closing += async (_, e) =>
        {
            Stop();
            if (stopped.IsCompleted) return;
            e.Cancel = true;
            await stopped;
            Dispatcher.UIThread.Post(Close);
        };
        Closed += (_, _) =>
        {
            ClearVoice();
            pending.Cancel();
            reader.Dispose();
            StillMouth.Show(null);
            LiveMouth.Show(null);
            Video.MediaPlayer = null;
            player?.Dispose();
            vlc?.Dispose();
            (Screen.Source as Bitmap)?.Dispose();
            try { Directory.Delete(temp, true); } catch (IOException) { }
        };
    }

    static void Options(ComboBox b, params string[] values) { b.ItemsSource = values; b.SelectedIndex = 0; }
    static int Number(ComboBox b) => int.TryParse((string?)b.SelectedItem, out var n) ? n : 0;
    async Task Guard(Func<Task> action)
    {
        IsEnabled = false;
        try { await action(); }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            Status.Text = ex.Message;
            if (readerMode && clip == null)
            {
                OpenError.Text = ex is GifException ? ex.Message : "Couldn’t open this video. Try a different file or a sample.";
                OpenError.IsVisible = true;
            }
            else if (readerMode)
            {
                PlayerError.Text = ex is GifException ? ex.Message : "Couldn’t open this video. Try another file.";
                PlayerError.IsVisible = true;
            }
        }
        finally { IsEnabled = true; }
    }
    async Task<string?> Pick(string title, params string[] patterns)
    {
        var files = await StorageProvider.OpenFilePickerAsync(new() { Title = title, FileTypeFilter = [new(title) { Patterns = patterns }] });
        return files.Count == 0 ? null : files[0].TryGetLocalPath();
    }
    static readonly string[] VideoPatterns = ["*.gif", "*.mp4", "*.mkv", "*.mov", "*.webm", "*.avi", "*.m4v"];

    string? DropPath(DragEventArgs e)
    {
        if (!IsEnabled || !readerMode || e.DataTransfer.TryGetFiles() is not [IStorageFile file]) return null;
        var path = file.TryGetLocalPath();
        return path != null && VideoPatterns.Contains("*" + Path.GetExtension(path), StringComparer.OrdinalIgnoreCase) ? path : null;
    }

    async Task Load()
    {
        var path = await Pick("Open video or animated GIF", VideoPatterns);
        if (path == null) return;
        await OpenLocalVideo(path);
    }
    async Task OpenLocalVideo(string path)
    {
        await LoadFile(path, null);
        Samples.SelectedIndex = -1;
    }
    bool FullSample() => sampleId != null && trial!.Start == 0 && Math.Abs(trial.End - clip!.Duration) < .001
        && File.Exists(Path.Combine(SamplesDir, "references", sampleId + ".txt"));
    async Task LoadFile(string path, string? name)
    {
        Stop();
        Library.IsVisible = false;
        if (Path.GetExtension(path).Equals(".gif", StringComparison.OrdinalIgnoreCase))
        {
            if (clip == null)
            {
                OpenError.Text = "Opening animation…";
                OpenError.IsVisible = true;
            }
            else Notice.Text = "Opening animation…";
        }
        var previous = clip;
        var opened = await Task.Run(() => GifInput.Open(path, temp));
        await stopped;
        clip = opened;
        if (previous?.OriginalGif != null)
        {
            try { File.Delete(previous.File); }
            catch (IOException) { /* Retry with the temporary directory on close. */ }
        }
        ++request;
        optionsOpen = lab;
        showGuesses = false;
        Details.Content = "Show guesses";
        sampleId = name;
        Samples.SelectedItem = name;
        experimentView = null;
        cast.Clear();
        SelectVoiceArea(null);
        focusArea = null;
        ResetWindows();
        meshes.Clear();
        SetMesh(false);
        LayoutReader();
        From.Maximum = To.Maximum = (decimal)clip.Duration;
        From.Value = 0;
        To.Value = Math.Min(name != null ? 30 : 10, To.Maximum);
        x = y = .5;
        Zoom.Value = 1;
        if (readerMode && !lab)
        {
            Empty.IsVisible = false;
            Play.IsEnabled = false;
            await ShowClip(clip.File, "SOURCE");
        }
        else await NewTrial();
        if (readerMode) BeginReading();
    }
    void UpdatePrediction()
    {
        if (readerMode) return;
        var text = Guess.Text?.Trim() ?? "";
        Commit.Content = text.Length == 0 ? "Commit abstention" : "Commit prediction";
        // Keep longer predictions in the wrapping editor so they don't cover the face.
        Caption.Text = LiveCaption.Text = text;
        Subtitle.IsVisible = LiveCaption.IsVisible = text.Length is > 0 and <= 65;
    }

    void SetAudioComparison(bool enabled)
    {
        AudioRate.IsVisible = AudioOptions.IsVisible = Audio.IsEnabled = enabled;
        Grid.SetColumn(RestoreBox, enabled ? 1 : 0);
        Grid.SetColumnSpan(RestoreBox, enabled ? 1 : 2);
        CompareAudio.Content = enabled ? "Audio comparison on · disable" : "Enable separate audio comparison";
    }
    async Task NewTrial()
    {
        Stop();
        if (dir != "" && Directory.Exists(dir)) Directory.Delete(dir, true);
        id = Guid.NewGuid().ToString("N");
        dir = Path.Combine(temp, id);
        trial = null;
        Methods.IsVisible = Setup.IsVisible = true;
        Prepared.IsVisible = ReadingBox.IsVisible = OpenError.IsVisible = false;
        Commit.Content = "Commit abstention";
        SideScroll.ScrollToHome();
        SetAudioComparison(false);
        Cubic.IsEnabled = ReviewSummary.IsVisible = Review.IsEnabled = ContextReview.IsEnabled = false;
        Choices.Children.Clear();
        speakers = null;
        MatchFaces.IsEnabled = FaceInfo.IsVisible = false;
        MatchFaces.Content = "Match voices to faces";
        AudioModel.IsEnabled = true;
        Turns.ItemsSource = null;
        Timeline.Children.Clear();
        ExportTurns.IsEnabled = TurnPanel.IsVisible = Diarize.IsEnabled = CountHint.IsEnabled = ByTurn.IsEnabled = false;
        readings.Clear();
        Results.Children.Clear();
        Guess.Text = "";
        Track.IsEnabled = Coverage.IsVisible = false;
        Reset.IsEnabled = Settings.IsEnabled = Results.IsEnabled = true;
        Versions.IsEnabled = Visual.IsEnabled = Listen.IsEnabled = Reveal.IsEnabled = Commit.IsEnabled = Guess.IsEnabled = false;
        Score.IsVisible = Hear.IsVisible = Empty.IsVisible = false;
        Hint.Text = "Prepare the clip to start a blind reading.";
        Status.Text = sampleId switch
        {
            "studio-pair" or "duet" => "Two moving faces · prepare the full clip, find speakers, then match voices to faces.",
            "atom-13" => "Occlusion example · watch the microphone cross the lower lip.",
            "atom-05" or "atom-15" => "Visual control · cutaway footage. The speaking face may be absent.",
            "atom-02" or "atom-03" or "atom-04" or "atom-08" or "atom-17" or "atom-18" => "Mixed footage · check for cuts away from the speaker.",
            _ => "Select a face and a time range up to 30 seconds."
        };
        await ShowClip(clip!.File, "SOURCE", (double)(From.Value ?? 0));
    }
    void UpdateClock()
    {
        var format = Seek.Maximum >= 3600 ? @"h\:mm\:ss" : @"mm\:ss";
        string Clock(double seconds) => TimeSpan.FromSeconds(seconds).ToString(format, CultureInfo.InvariantCulture);
        Time.Text = readerMode ? $"{Clock(Seek.Value)}  /  {Clock(Seek.Maximum)}" : $"{Seek.Value:F2} s";
    }

    void SetTime(double seconds)
    {
        updating = true;
        Seek.Value = seconds;
        updating = false;
    }
    async Task ShowClip(string path, string label, double start = 0)
    {
        Stop();
        var info = path == clip!.File ? clip : await Task.Run(() => Lab.Probe(path));
        current = path;
        Transport.IsEnabled = true;
        if (!readerMode) Play.IsEnabled = true;
        Badge.Text = label + "  /  MUTED";
        updating = true;
        Seek.Maximum = info.Duration;
        updating = false;
        SetTime(start);
        UpdateClock();
        UpdateActive();
        await Preview();
    }
    async Task Preview()
    {
        int ticket = ++request;
        await Task.Delay(90);
        if (ticket != request) return;
        var image = Path.Combine(temp, $"{ticket}.png");
        var at = Math.Clamp(Seek.Value, 0, Math.Max(0, Seek.Maximum - .05));
        var index = (int)(at / Chunk);
        var path = current;
        await EnsureMesh(index);
        if (ticket != request) return;

        try
        {
            await Task.Run(() => Lab.Frame(path, at, image));
            if (ticket != request) return;
            var old = Screen.Source as Bitmap;
            Screen.Source = new Bitmap(image);
            old?.Dispose();
            ShowFrame(StillMesh, at);
            if (readerMode) DrawWords();
            ShowMouth(StillMouth, at);
            Mark();
        }
        catch (Exception ex) { if (ticket == request) Status.Text = ex.Message; }
        finally { File.Delete(image); }
    }
    Rect ImageBounds()
    {
        var size = Screen.Source!.Size;
        var scale = Math.Min(Screen.Bounds.Width / size.Width, Screen.Bounds.Height / size.Height);
        return new Rect(Screen.Bounds.Size).CenterRect(new Rect(size * scale));
    }
    void Mark()
    {
        Factor.Text = $"{Zoom.Value:F1}×";
        if (readerMode && focusArea is { } area && Screen.Source != null && !timer.IsEnabled)
        {
            var bounds = ImageBounds();
            // Show the accepted nose position, not the larger landmark detector crop.
            var size = 2 * .32 * .44 * Math.Min(bounds.Width, bounds.Height);
            Target.Width = Target.Height = size;
            Target.Margin = new Thickness(
                bounds.X + Math.Clamp(area.X * bounds.Width - size / 2, 0, bounds.Width - size),
                bounds.Y + Math.Clamp(area.Y * bounds.Height - size / 2, 0, bounds.Height - size), 0, 0);
            Target.IsVisible = true;
            return;
        }
        Target.IsVisible = !readerMode && trial == null && Screen.Source != null && Zoom.Value > 1;
        if (!Target.IsVisible) return;
        var box = ImageBounds();
        var half = .5 / Zoom.Value;
        Target.Width = box.Width / Zoom.Value;
        Target.Height = box.Height / Zoom.Value;
        Target.Margin = new Thickness(box.X + box.Width * (Math.Clamp(x, half, 1 - half) - half),
            box.Y + box.Height * (Math.Clamp(y, half, 1 - half) - half), 0, 0);
    }
    async Task Prepare()
    {
        Stop();
        Status.Text = "Preparing clip…";
        var t = new Trial((double)(From.Value ?? 0), (double)(To.Value ?? 0), x, y, Zoom.Value, Number(Pixels), Number(Frames), Number(Audio),
            (string)Restore.SelectedItem!, (string)ControlMode.SelectedItem!, AudioOptions.IsVisible);
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        await Task.Run(() => Lab.Prepare(clip!, t, dir));
        trial = t;
        Setup.IsVisible = false;
        Prepared.IsVisible = ReadingBox.IsVisible = true;
        Selection.Text = $"{t.Start:0.##}–{t.End:0.##} s   ·   {t.Zoom:0.#}×   ·   {(t.CompareAudio ? "Audio comparison" : "Silent")}";
        SideScroll.ScrollToHome();
        Settings.IsEnabled = Target.IsVisible = false;
        Commit.IsEnabled = Guess.IsEnabled = true;
        Versions.IsEnabled = Track.IsEnabled = Visual.IsEnabled = t.Control != "No evidence";
        Cubic.IsEnabled = Review.IsEnabled = ContextReview.IsEnabled = Visual.IsEnabled && Environment.GetEnvironmentVariable("RML_VISUAL") == null && File.Exists(Path.Combine(Root, "models", "visual", "lipread_ctc.int8.onnx"));
        Diarize.IsEnabled = CountHint.IsEnabled = Listen.IsEnabled = File.Exists(FileAt("audio.wav"));
        Output.IsEnabled = t.Restoration is "Bicubic" or "Sharpen";
        if (Visual.IsEnabled) await ShowClip(FileAt(Output.IsEnabled ? "visual.mp4" : "input.mp4"), Output.IsEnabled ? "RESTORED" : "DEGRADED");
        else
        {
            request++;
            Transport.IsEnabled = false;
            (Screen.Source as Bitmap)?.Dispose();
            Screen.Source = null;
            Badge.Text = "NO EVIDENCE";
        }
        Hint.Text = "Select a reading to edit it, or leave the box empty to abstain.";
        Status.Text = "Settings locked for this trial. New trial reopens the controls.";
    }
    async Task TrackMouth()
    {
        Stop();
        Status.Text = "Tracking the selected face…";
        var python = Environment.GetEnvironmentVariable("RML_TRACK_PYTHON") ?? Path.Combine(Root, ".venv", "bin", "python");
        var output = FileAt("landmarks.mp4");
        var json = await Task.Run(() => Lab.Run(python, Path.Combine(Root, "workers", "landmarks.py"), FileAt("input.mp4"), output));
        using var info = System.Text.Json.JsonDocument.Parse(json);
        var r = info.RootElement;
        var width = r.GetProperty("median_px").ToString();
        Coverage.Text = $"Face detected in {r.GetProperty("detected")}/{r.GetProperty("frames")} frames" +
            (width == "" ? "." : $" · median mouth width {width} px");
        Coverage.IsVisible = true;
        await ShowClip(output, "LANDMARKS");
        Status.Text = "Overlay on degraded frames only. A detected face does not guarantee visible lips.";
    }
    async Task Recognise(bool visual)
    {
        Stop();
        var custom = Environment.GetEnvironmentVariable("RML_VISUAL");
        var installed = File.Exists(Path.Combine(Root, "models", "visual", "lipread_ctc.int8.onnx"));
        var bundled = visual && custom == null && installed;
        var path = visual ? custom ?? (installed ? Path.Combine(Root, "workers", "lipread.py") : await Pick("Choose trusted visual worker", "*.py")) : await WhisperPath();
        var interpreter = bundled ? Environment.GetEnvironmentVariable("RML_PYTHON") ?? Path.Combine(Root, ".venv", "bin", "python") : null;
        if (path == null) return;
        Status.Text = visual ? "Reading silent frames…" : "Listening to isolated audio…";
        var beam = AudioModel.SelectedIndex == 2;
        var result = visual ? await Task.Run(() => Lab.Watch(path, FileAt("visual.mp4"), interpreter)) :
            await Task.Run(() => Lab.Listen(path, FileAt("audio.wav"), beam));
        (visual ? Visual : Listen).IsEnabled = false;
        AddReading(result);
    }
    void AddReading(Reading result)
    {
        if (result.Source is "Turns" or "Whisper") AudioModel.IsEnabled = false;
        readings.Add(result);
        var line = new Button
        {
            Name = result.Source + "Reading",
            Content = new TextBlock
            {
                Text = $"{result.Source}   ·   {result.Milliseconds} ms    {(result.Text == "" ? "[abstained]" : result.Text)}",
                TextTrimming = Avalonia.Media.TextTrimming.CharacterEllipsis
            },
            HorizontalAlignment = Avalonia.Layout.HorizontalAlignment.Stretch,
            HorizontalContentAlignment = Avalonia.Layout.HorizontalAlignment.Left
        };
        ToolTip.SetTip(line, result.Text);
        line.Click += (_, _) => Guess.Text = result.Text;
        Results.Children.Add(line);
        Status.Text = readings.Any(r => !Lab.Words(r.Text).SequenceEqual(Lab.Words(result.Text)))
            ? "Readings disagree. Inspect both before committing." : "Reading complete. No calibrated confidence available.";
    }
    [System.Runtime.InteropServices.DllImport("libc", EntryPoint = "setenv")]
    static extern int SetNativeEnvironment(string key, string value, int replace);
    async Task Start(bool audio)
    {
        Stop();
        await stopped;
        if (player == null)
        {
            var lib = Environment.GetEnvironmentVariable("RML_VLC");
            if (OperatingSystem.IsMacOS() && lib == null)
            {
                var local = Path.Combine(Root, ".runtime/VLC.app/Contents/MacOS/lib");
                lib = Directory.Exists(local) ? local : "/Applications/VLC.app/Contents/MacOS/lib";
            }
            if (OperatingSystem.IsMacOS())
                SetNativeEnvironment("VLC_PLUGIN_PATH", Path.GetFullPath(Path.Combine(lib!, "..", "plugins")), 1);
            Core.Initialize(lib);
#if DEBUG
            if (Environment.GetCommandLineArgs().Any(a => a.StartsWith("--ux-", StringComparison.Ordinal)))
            {
                // Exercise VLC timing without a desktop window or audio device.
                vlc = new LibVLC("--vout=dummy", "--aout=dummy", "--no-video-title-show", "--no-sub-autodetect-file");
                player = new MediaPlayer(vlc);
            }
            else
#endif
            {
                vlc = new LibVLC("--no-video-title-show", "--no-sub-autodetect-file");
                player = new MediaPlayer(vlc);
                Video.MediaPlayer = player;
            }
        }
        ++request;
        await EnsureMesh(WindowIndex);
        var path = current;
        Video.IsVisible = Video.MediaPlayer != null;
        await Dispatcher.UIThread.InvokeAsync(() => { }, DispatcherPriority.Background);
        using var media = new Media(vlc!, path, FromType.FromPath);
        media.AddOption(":no-spu");
        if (!audio) media.AddOption(":no-audio");
        var at = Seek.Value;
        if (!readerMode && current == clip!.File && trial != null && (at < trial.Start || at >= trial.End)) at = trial.Start;
        playbackStart = at;
        media.AddOption(":start-time=" + at.ToString(CultureInfo.InvariantCulture));
        if (!readerMode && current == clip!.File && trial != null) media.AddOption(":stop-time=" + trial.End.ToString(CultureInfo.InvariantCulture));
        if (!player.Play(media)) { Video.IsVisible = false; throw new Exception("VLC could not play this clip."); }
        if (readerMode) DrawWords();
        Play.Content = "Ⅱ  Pause";
        Target.IsVisible = false;
        timer.Start();

        if (ShowMesh || readerMode && adaptive)
        {
            lastTime = -1;
            ShowFrame(LiveMesh, at);
            ShowMouth(LiveMouth, at);
            meshTimer.Start();
        }
    }
    void Stop()
    {
        var wasPlaying = timer.IsEnabled;
        timer.Stop();
        StopVoice();
        meshTimer.Stop();
        LiveMesh.Show(null, 0);
        LiveMouth.Show(null);
        if (!readerMode) { LiveCaption.Text = Guess.Text; LiveCaption.IsVisible = Subtitle.IsVisible; }
        // VLC may wait for the native view to release a frame on the UI thread.
        if (wasPlaying && player != null) stopped = Task.Run(player.Stop);
        Video.IsVisible = false;
        Play.Content = "▶  Play";
    }
}
