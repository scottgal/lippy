using System.Diagnostics;
using System.Text.Json;
using Avalonia.Controls;
using LibVLCSharp.Shared;

namespace ReadMyLips;

public partial class Studio
{
    readonly bool voiceAvailable = File.Exists(Path.Combine(Root, "models", "voice", "model.onnx"));
    MediaPlayer? narrator;
    CancellationTokenSource? rendering;
    string? voiceFile;
    bool voiceOn;
    int voiceRequest;

    void InitialiseVoice()
    {
        Voice.Click += async (_, _) =>
        {
            if (voiceOn)
            {
                ClearVoice();
                Play.IsEnabled = !Processing.IsVisible;
                VoiceState();
                return;
            }
            var ticket = ++voiceRequest;
            var token = pending.Token;
            var start = !timer.IsEnabled;
            voiceOn = true;
            VoiceState();
            await processing;
            if (ticket != voiceRequest || token.IsCancellationRequested || !voiceOn || !readerMode) return;
            if (!Voice.IsEnabled)
            {
                voiceOn = false;
                VoiceState();
                return;
            }
            await RenderVoice();
            if (ticket == voiceRequest && start && !token.IsCancellationRequested && voiceOn && voiceFile != null &&
                readerMode && !GuidePage.IsVisible && !timer.IsEnabled)
                await Guard(PlayReader);
        };
        VoiceState();
    }

    void VoiceState()
    {
        Voice.IsVisible = readerMode && voiceAvailable;
        Voice.Classes.Set("primary", voiceOn);
        Voice.Content = !voiceOn ? "Revoice" : voiceFile == null ? "Cancel" : "Mute";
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
        voiceRequest++;
        voiceOn = false;
        rendering?.Cancel();
        rendering = null;
        if (voiceFile != null)
        {
            try { File.Delete(voiceFile); } catch (IOException) { }
            voiceFile = null;
        }
    }

    async Task RenderVoice()
    {
        if (clip == null || !readerMode || !voiceOn || rendering != null) return;
        using var source = new CancellationTokenSource();
        rendering = source;
        if (!timer.IsEnabled) Play.IsEnabled = false;
        PlayerError.IsVisible = false;
        VoiceState();
        var path = Path.Combine(temp, Guid.NewGuid().ToString("N") + ".wav");
        try
        {
            var count = (int)Math.Ceiling(clip.Duration * 25);
            var sections = windows.OrderBy(p => p.Key).Select(p => (p.Key, p.Value.Result)).ToArray();

            var spans = await Task.Run(() => sections.SelectMany(section =>
            {
                int offset = section.Key * Chunk * 25;
                return VoiceSpan.Plan(section.Result, offset, Math.Min(Chunk * 25, count-offset));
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
