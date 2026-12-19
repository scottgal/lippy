using System.Globalization;
using System.Text.Json;

namespace ReadMyLips;

public partial class Studio
{
    readonly Dictionary<int, Task<string>> meshes = [];
    bool meshEnabled;
    double playbackOffset;
    bool ShowMesh => readerMode && meshEnabled;

    void InitialiseMesh()
    {
#if DEBUG
        if (Environment.GetEnvironmentVariable("RML_MESH_TEST") is string fixture)
            Opened += async (_, _) =>
            {
                try
                {
                    await LoadFile(fixture, null);
                    SetMesh(true);
                    await Task.WhenAll(MeshVideo(0),MeshVideo(1),ReadWindow(1));
                    SetTime(11.2);
                    await Preview();
                    await Start(false);
                    for (int i = 0; i < 70 && Seek.Value < 12.3; ++i) await Task.Delay(100);
                    if (playbackOffset != 12 || Seek.Value < 12.3 || player!.VoutCount == 0)
                        throw new Exception($"Overlay transition failed at {Seek.Value} s");
                    Stop();
                    SetTime(13.5);
                    await Preview();
                    await Start(false);
                    await Task.Delay(1100);
                    if (playbackOffset != 12 || Seek.Value < 13.5 || player.VoutCount == 0)
                        throw new Exception("Mesh seek failed");
                    Stop();
                    SetMesh(false);
                    await Start(false);
                    await Task.Delay(1100);
                    if (playbackOffset != 0 || Seek.Value < 13.5 || player.VoutCount == 0)
                        throw new Exception("Original video seek failed");
                    Console.WriteLine($"Mesh transition and seek passed at {Seek.Value}s");
                }
                catch (Exception ex) { Console.Error.WriteLine(ex); Environment.ExitCode = 1; }
                finally { Close(); }
            };
#endif
        Mesh.Click += async (_, _) => await Guard(async () =>
        {
            var resume = timer.IsEnabled;
            Stop();
            SetMesh(!meshEnabled);
            if (resume) await PlayReader();
            else await Preview();
        });
    }

    void SetMesh(bool on)
    {
        meshEnabled = on;
        Mesh.Content = on ? "Hide mesh" : "Face mesh";
        Mesh.Classes.Set("primary", on);
    }

    async Task<string> MeshVideo(int index)
    {
        if (meshes.TryGetValue(index, out var task)) return await task;
        foreach (var old in meshes.Keys.Where(i => Math.Abs(i-index)>1 && meshes[i].IsCompletedSuccessfully).ToArray())
        {
            try { File.Delete(meshes[old].Result); }
            catch (IOException) { continue; }
            meshes.Remove(old);
        }
        var video = clip!;
        var start = Chunk * index;
        var duration = Math.Min(Chunk,video.Duration-start);
        var path = Path.Combine(temp, Guid.NewGuid().ToString("N")+".mp4");
        var python = Environment.GetEnvironmentVariable("RML_TRACK_PYTHON") ??
            Environment.GetEnvironmentVariable("RML_PYTHON") ?? Path.Combine(Root,".venv","bin","python");
        task = Task.Run(() =>
        {
            var json = Lab.Run(python, Path.Combine(Root,"workers","face_mesh.py"),video.File,path,
                start.ToString(CultureInfo.InvariantCulture),duration.ToString(CultureInfo.InvariantCulture));
            using var report = JsonDocument.Parse(json);
            if (report.RootElement.GetProperty("frames").GetInt32() < 1)
                throw new InvalidDataException("No frames rendered.");
            return path;
        });
        meshes[index] = task;
        try { return await task; }
        catch
        {
            if (meshes.GetValueOrDefault(index)==task) meshes.Remove(index);
            throw;
        }
    }

    async Task<string> DisplaySource(int index)
    {
        if (!ShowMesh) return current;
        if (!meshes.TryGetValue(index,out var task) || !task.IsCompletedSuccessfully)
            Notice.Text = "Mapping faces…";
        try
        {
            var path = await MeshVideo(index);
            if (ShowMesh && index==WindowIndex) DrawWords();
            return path;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            if (ShowMesh && index==WindowIndex)
            {
                SetMesh(false);
                Notice.Text="Mesh unavailable. Check the face landmark model.";
            }
            return current;
        }
    }
}
