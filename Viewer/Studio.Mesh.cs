using Avalonia.Controls;
using Avalonia.Platform.Storage;
using System.Globalization;
using System.Text.Json;

namespace ReadMyLips;

public partial class Studio
{
    readonly Dictionary<int, Task<FaceTrack>> meshes = [];
    bool meshEnabled;
    readonly Avalonia.Threading.DispatcherTimer meshTimer = new() { Interval = TimeSpan.FromMilliseconds(40) };
    readonly System.Diagnostics.Stopwatch meshClock = new();
    long lastTime = -1;
    bool ShowMesh => readerMode && meshEnabled;

    async Task ExportMesh(string format)
    {
        if (clip == null || !readerMode) return;
        if (timer.IsEnabled) { Stop(); await Preview(); }
        var source = clip.File;
        var start = Seek.Value;
        if (clip.Duration - start < .08) start = 0;
        var duration = Math.Min(4, clip.Duration - start);
        var file = await StorageProvider.SaveFilePickerAsync(new FilePickerSaveOptions
        {
            Title = "Save up to four seconds from this frame",
            SuggestedFileName = $"{Path.GetFileNameWithoutExtension(clip.OriginalGif ?? source)}-mesh.{format}",
            DefaultExtension = format,
            FileTypeChoices = [new(format.ToUpperInvariant()) { Patterns = [$"*.{format}"] }]
        });
        if (file?.TryGetLocalPath() is not string path) return;
        PlayerError.IsVisible = false;
        if (!Path.GetExtension(path).Equals("." + format, StringComparison.OrdinalIgnoreCase) ||
            new[] { source, clip.OriginalGif }.Any(input => string.Equals(input, path, StringComparison.OrdinalIgnoreCase)))
        {
            PlayerError.Text = $"Choose a different .{format} file.";
            PlayerError.IsVisible = true;
            return;
        }
        var python = Environment.GetEnvironmentVariable("RML_TRACK_PYTHON") ??
            Environment.GetEnvironmentVariable("RML_PYTHON") ?? Path.Combine(Root,".venv","bin","python");
        var opacity = MeshOpacity.Value / 100;
        var label = Mesh.Content;
        Mesh.Content = "Saving…";
        try
        {
            await Task.Run(() => Lab.Run(python, Path.Combine(Root, "workers", "export_mesh.py"),
                source, path, start.ToString(CultureInfo.InvariantCulture), duration.ToString(CultureInfo.InvariantCulture),
                opacity.ToString(CultureInfo.InvariantCulture)));
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error);
            PlayerError.Text = "Couldn’t save the mesh. Check the destination and try a frame with a visible face.";
            PlayerError.IsVisible = true;
        }
        finally { Mesh.Content = label; }
    }

    void InitialiseMesh()
    {
        var menu = new ContextMenu();
        foreach (var format in new[] { "gif", "mp4" })
        {
            var save = new MenuItem { Header = $"Save mesh {format.ToUpperInvariant()}…" };
            save.Click += async (_, _) => await Guard(() => ExportMesh(format));
            menu.Items.Add(save);
        }
        Mesh.ContextMenu = menu;
        ToolTip.SetTip(Mesh, "Show facial landmarks. Right-click to save the next four seconds as GIF or MP4.");
#if DEBUG
        if (Environment.GetEnvironmentVariable("RML_MESH_TEST") is string fixture)
            Opened += async (_, _) =>
            {
                try
                {
                    await LoadFile(fixture, null);
                    await processing;
                    SetMesh(true);
                    await Task.WhenAll(MapFaces(0),MapFaces(1),ReadWindow(0),ReadWindow(1));
                    SetTime(11.2);
                    await Preview();
                    await Start(false);
                    for (int i = 0; i < 70 && Seek.Value < 12.3; ++i) await Task.Delay(100);
                    if (LiveMesh.Bounds.Width <= 0 || Seek.Value < 12.3 || player!.VoutCount == 0)
                        throw new Exception($"Overlay transition failed at {Seek.Value} s");
                    if (!LiveMesh.HasFaces) throw new Exception("Missing live face geometry");
                    MeshOpacity.Value = 20;
                    if (Math.Abs(LiveMesh.Opacity - .2) > .001 || !timer.IsEnabled)
                        throw new Exception("Live mesh fade failed");
                    Stop();
                    SetTime(13.5);
                    await Preview();
                    if (!StillMesh.HasFaces || Math.Abs(StillMesh.Opacity - .2) > .001)
                        throw new Exception("Paused mesh fade failed");
                    await Start(false);
                    await Task.Delay(1100);
                    if (LiveMesh.Bounds.Width <= 0 || Seek.Value < 13.5 || player.VoutCount == 0)
                        throw new Exception("Mesh seek failed");
                    Stop();
                    SetMesh(false);
                    await Start(false);
                    await Task.Delay(1100);
                    if (LiveMesh.HasFaces || Seek.Value < 13.5 || player.VoutCount == 0)
                        throw new Exception("Original video seek failed");
                    Console.WriteLine($"Mesh transition and seek passed at {Seek.Value}s");
                }
                catch (Exception ex) { Console.Error.WriteLine(ex); Environment.ExitCode = 1; }
                finally { Close(); }
            };
#endif
        meshTimer.Tick += (_, _) =>
        {
            if (player == null || !(ShowMesh || readerMode && adaptive)) return;
            // VLC updates its time less often than the 25 fps landmark track.
            var now = player.Time;
            if (now != lastTime)
            {
                lastTime = now;
                meshClock.Restart();
            }
            var time = Math.Max(playbackStart, (now + Math.Min(300, meshClock.ElapsedMilliseconds)) / 1000d);
            if (ShowMesh) ShowFrame(LiveMesh, time);
            if (ShowDetail) ShowMouth(LiveMouth, time);
            if (readerMode && adaptive) DrawWords(time);
        };
        MeshOpacity.ValueChanged += (_, _) => SetOpacity();
        SetOpacity();
        Mesh.Click += async (_, _) => await Guard(async () =>
        {
            SetMesh(!meshEnabled);
            if (!ShowMesh) return;
            await EnsureMesh(WindowIndex);
            if (!ShowMesh) return;
            if (timer.IsEnabled) meshTimer.Start();
            else ShowFrame(StillMesh, Seek.Value);
        });
    }

    void SetOpacity()
    {
        LiveMesh.Opacity = StillMesh.Opacity = MeshOpacity.Value / 100;
    }

    void SetMesh(bool on)
    {
        meshEnabled = on;
        MeshOpacity.IsVisible = on;
        Mesh.Content = on ? "Hide mesh" : "Face mesh";
        Mesh.Classes.Set("primary", on);
        if (!on)
        {
            if (!adaptive || !readerMode) meshTimer.Stop();
            StillMesh.Show(null, 0);
            LiveMesh.Show(null, 0);
        }
    }

    void ShowFrame(FaceOverlay overlay, double seconds)
    {
        var index = (int)(seconds / Chunk);
        if (ShowMesh && meshes.TryGetValue(index, out var task) && task.IsCompletedSuccessfully)
            overlay.Show(task.Result, PlaybackClock.Frame(seconds - index * Chunk));
        else overlay.Show(null, 0);
    }

    Task<FaceTrack> MapFaces(int index)
    {
        if (meshes.TryGetValue(index, out var cached)) return cached;
        foreach (var old in meshes.Keys.Where(i => Math.Abs(i-index)>1 && meshes[i].IsCompleted).ToArray())
            meshes.Remove(old);
        var video = clip!;
        var start = Chunk * index;
        var duration = Math.Min(Chunk,video.Duration-start);
        var python = Environment.GetEnvironmentVariable("RML_TRACK_PYTHON") ??
            Environment.GetEnvironmentVariable("RML_PYTHON") ?? Path.Combine(Root,".venv","bin","python");
        return meshes[index] = Task.Run(() =>
        {
            var json = Lab.Run(python, Path.Combine(Root,"workers","face_mesh.py"),video.File,
                start.ToString(CultureInfo.InvariantCulture),duration.ToString(CultureInfo.InvariantCulture));
            var result = JsonSerializer.Deserialize<FaceTrack>(json);
            if (result == null || result.Frames.Length == 0)
                throw new InvalidDataException("No frames mapped.");
            return result;
        });
    }

    async Task EnsureMesh(int index)
    {
        if (!ShowMesh || index * Chunk >= clip!.Duration) return;
        var task = MapFaces(index);
        if (!task.IsCompleted) Notice.Text = "Mapping faces…";
        try
        {
            await task;
            if (ShowMesh && index == WindowIndex) DrawWords();
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            if (meshes.GetValueOrDefault(index) != task) return;
            meshes.Remove(index);
            if (ShowMesh && index == WindowIndex)
            {
                SetMesh(false);
                Notice.Text = "Mesh unavailable. Check the face landmark model.";
            }
        }
    }
}
