using System.Buffers.Binary;
using System.Globalization;
using System.Text.Json;

namespace ReadMyLips;

public sealed class GifException(string message, Exception? cause = null) : Exception(message, cause);

public static class GifInput
{
    public static Clip Open(string file, string temp)
    {
        file = Path.GetFullPath(file);
        Span<byte> header = stackalloc byte[10];
        using var stream = File.OpenRead(file);
        if (stream.ReadAtLeast(header, 10, false) != 10 ||
            !(header[..6].SequenceEqual("GIF89a"u8) || header[..6].SequenceEqual("GIF87a"u8)))
        {
            if (Path.GetExtension(file).Equals(".gif", StringComparison.OrdinalIgnoreCase))
                throw new GifException("This file isn’t a readable GIF. Choose an animated GIF or video.");
            return Lab.Probe(file);
        }
        int width = BinaryPrimitives.ReadUInt16LittleEndian(header[6..]);
        int height = BinaryPrimitives.ReadUInt16LittleEndian(header[8..]);
        if (stream.Length > 128L * 1024 * 1024 || width is < 2 or > 4096 || height is < 2 or > 4096)
            throw new GifException("Choose a GIF up to 128 MB with sides between 2 and 4096 pixels.");
        var path = Path.Combine(temp, $"animation-{Guid.NewGuid():N}.mp4");
        try
        {
            // Probe one cycle before allocating a decoded frame or creating the proxy.
            using var doc = JsonDocument.Parse(Lab.Run("ffprobe", "-v", "error", "-f", "gif", "-ignore_loop", "1",
                "-show_entries", "stream=duration,nb_frames", "-of", "json", file));
            var video = doc.RootElement.GetProperty("streams")[0];
            if (!video.TryGetProperty("nb_frames", out var count) || !int.TryParse(count.GetString(), out int frames) || frames < 2)
                throw new GifException("Choose an animated GIF with at least two frames.");
            if (!video.TryGetProperty("duration", out var length) ||
                !double.TryParse(length.GetString(), CultureInfo.InvariantCulture, out double seconds) || !(seconds is >= .1 and <= 120))
                throw new GifException("Choose a GIF lasting 0.1 to 120 seconds per loop.");
            if ((long)width * height * Math.Max(frames, Math.Ceiling(seconds * 25)) > 1_500_000_000)
                throw new GifException("This GIF needs too much processing. Try a shorter or smaller version.");
            Lab.Run("ffmpeg", "-v", "error", "-xerror", "-f", "gif", "-ignore_loop", "1", "-i", file,
                "-map", "0:v:0", "-an", "-map_metadata", "-1", "-vf", "fps=25,pad=ceil(iw/2)*2:ceil(ih/2)*2",
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-crf", "12", "-t", "120", path);
            var clip = Lab.Probe(path);
            if (Math.Abs(clip.Duration - seconds) > .041) throw new InvalidDataException("Incomplete GIF");
            return clip with { OriginalGif = file };
        }
        catch (Exception error)
        {
            File.Delete(path);
            if (error is GifException) throw;
            throw new GifException("Couldn’t decode this animation. Check the GIF and available disk space.", error);
        }
    }
}
