using System.Reflection;

namespace ReadMyLips;

// A same-version rebuild may contain new Python code. Keep expensive model
// installs, but never launch workers from a previous executable.
public static class WorkerPayload
{
    public static void Refresh(string root, Assembly assembly)
    {
        const string prefix = "payload.workers/";
        var names = assembly.GetManifestResourceNames()
            .Where(n => n.StartsWith(prefix, StringComparison.Ordinal)).ToArray();
        if (names.Length == 0) throw new InvalidDataException("Missing visual workers.");
        var folder = Directory.CreateDirectory(Path.Combine(root, "workers")).FullName;
        foreach (var name in names)
        {
            using var source = assembly.GetManifestResourceStream(name)!;
            using var content = new MemoryStream();
            source.CopyTo(content);
            var file = Path.Combine(folder, name[prefix.Length..]);
            var bytes = content.ToArray();
            if (File.Exists(file) && File.ReadAllBytes(file).AsSpan().SequenceEqual(bytes)) continue;
            var temp = Path.Combine(folder, Path.GetRandomFileName());
            try
            {
                File.WriteAllBytes(temp, bytes);
                File.Move(temp, file, overwrite: true);
            }
            finally { File.Delete(temp); }
        }
    }
}
