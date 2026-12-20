using System.Diagnostics;
using System.Text.Json;
using Avalonia.Controls;
using LibVLCSharp.Shared;

namespace ReadMyLips;

public partial class Studio
{
    static readonly string[] Voices = ["Jasper", "Bella", "Bruno", "Luna", "Hugo", "Rosie", "Leo", "Kiki"];
    readonly List<(double X, double Y, int Voice)> cast = [];
    readonly bool voiceAvailable = File.Exists(Path.Combine(Root, "models", "voice", "model.onnx"));
    int voiceId, areaIndex = -1, defaultVoice;
    MediaPlayer? narrator;
    CancellationTokenSource? rendering;
    string? voiceFile;
    bool voiceOn;

    void InitialiseVoice()
    {
        Voice.Click += (_, _) => SwitchVoice(!voiceOn);
        var menu = new ContextMenu();
        for (int i = 0; i < Voices.Length; i++)
        {
            int id = i;
            var item = new MenuItem { Header = Voices[i] + (i % 2 == 0 ? " · Male" : " · Female") };
            item.Click += (_, _) =>
            {
                if (areaIndex < 0) defaultVoice = id;
                else cast[areaIndex] = cast[areaIndex] with { Voice = id };
                voiceId = id;
                SwitchVoice(true);
            };
            menu.Items.Add(item);
        }
        Voice.ContextMenu = menu;
        VoiceState();
    }

    void SelectVoiceArea((double X, double Y)? area)
    {
        areaIndex = -1;
        voiceId = defaultVoice;
        if (area is { } p)
        {
            areaIndex = cast.FindIndex(a => Math.Abs(a.X-p.X) < .10 && Math.Abs(a.Y-p.Y) < .14);
            if (areaIndex < 0)
            {
                areaIndex = cast.Count;
                cast.Add((p.X, p.Y, (defaultVoice + areaIndex) % Voices.Length));
            }
            voiceId = cast[areaIndex].Voice;
        }
        VoiceState();
    }

    void VoiceState()
    {
        Voice.IsVisible = readerMode && voiceAvailable;
        Voice.Classes.Set("primary", voiceOn);
        Voice.Content = rendering != null ? "…" : voiceOn ? Voices[voiceId] : "Voice";
        ToolTip.SetTip(Voice, $"Read subtitles aloud with {Voices[voiceId]}. Right-click to change voice.");
    }

    int driftTicks;

    void SyncVoice(long videoTime)
    {
        if (narrator == null && voiceOn && voiceFile != null && videoTime >= playbackStart * 1000)
        {
            // Allow the video decoder to open before starting the much faster WAV decoder.
            StartVoice(videoTime / 1000d);
            return;
        }
        // VLC updates both clocks in coarse steps. Ignore a single stale reading.
        if (narrator == null || !narrator.IsPlaying || videoTime < 0) return;
        if (Math.Abs(narrator.Time-videoTime) < 300) driftTicks = 0;
        else if (++driftTicks >= 3)
        {
            narrator.Time = videoTime;
            driftTicks = 0;
        }
    }

    void StopVoice()
    {
#if DEBUG
        if (narrator != null) Console.WriteLine($"Voice position {narrator.Time} ms, video {player?.Time} ms");
#endif
        narrator?.Stop();
        narrator?.Dispose();
        narrator = null;
        driftTicks = 0;
    }

    void ClearVoice()
    {
        StopVoice();
        rendering?.Cancel();
        rendering = null;
        if (voiceFile != null)
        {
            try { File.Delete(voiceFile); } catch (IOException) { }
            voiceFile = null;
        }
    }

    void SwitchVoice(bool on)
    {
        ClearVoice();
        Play.IsEnabled = true;
        PlayerError.IsVisible = false;
        voiceOn = on;
        VoiceState();
        if (on) _ = RenderVoice();
    }

    async Task RenderVoice()
    {
        if (clip == null || !readerMode || !voiceOn || rendering != null) return;
        using var source = new CancellationTokenSource();
        rendering = source;
        if (!timer.IsEnabled) Play.IsEnabled = false;
        VoiceState();
        var path = Path.Combine(temp, Guid.NewGuid().ToString("N") + ".wav");
        try
        {
            var count = (int)Math.Ceiling(clip.Duration * 25);
            var sections = windows.OrderBy(p => p.Key).Select(p => (p.Key, p.Value.Result)).ToArray();
            var id = voiceId;
            var spans = await Task.Run(() => sections.SelectMany(section =>
            {
                int offset = section.Key * Chunk * 25;
                return VoiceSpan.Plan(section.Result, offset, Math.Min(Chunk * 25, count-offset), id);
            }).ToArray(), source.Token);
            source.Token.ThrowIfCancellationRequested();
            var info = new ProcessStartInfo(Environment.GetEnvironmentVariable("RML_PYTHON") ??
                Path.Combine(Root, ".venv", "bin", "python"))
            {
                UseShellExecute = false, RedirectStandardInput = true,
                ArgumentList = { Path.Combine(Root, "workers", "revoice.py"), path }
            };
            using var process = Process.Start(info) ?? throw new IOException();
            using var registration = source.Token.Register(() =>
            {
                try { if (!process.HasExited) process.Kill(true); } catch (InvalidOperationException) { }
            });
            await JsonSerializer.SerializeAsync(process.StandardInput.BaseStream, spans, cancellationToken: source.Token);
            process.StandardInput.Close();
            await process.WaitForExitAsync();
            source.Token.ThrowIfCancellationRequested();
            if (process.ExitCode != 0) throw new IOException("Voice rendering failed");
            voiceFile = path;

        }
        catch (Exception ex)
        {
            if (!source.IsCancellationRequested)
            {
                Console.Error.WriteLine(ex);
                voiceOn = false;
                PlayerError.Text = "Voice unavailable. Subtitles are still available.";
                PlayerError.IsVisible = true;
            }
        }
        finally
        {
            if (voiceFile != path)
                try { File.Delete(path); } catch (IOException) { }
            if (rendering == source)
            {
                rendering = null;
                if (readerMode) Play.IsEnabled = true;
                VoiceState();
            }
        }
    }

    void StartVoice(double position)
    {
        if (!readerMode || !voiceOn || voiceFile == null || vlc == null) return;
        StopVoice();
        narrator = new MediaPlayer(vlc);
        using var track = new Media(vlc, voiceFile, FromType.FromPath);
        track.AddOption(FormattableString.Invariant($":start-time={position}"));
        narrator.Play(track);
    }
}
