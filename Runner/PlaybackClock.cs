namespace ReadMyLips;

public static class PlaybackClock
{
    public const int Fps = 25;
    public const int SampleFrames = Fps / 5;
    public const int WindowSeconds = 12;
    public const int WindowFrames = WindowSeconds * Fps;
    public static int Frame(double seconds) => (int)Math.Floor(seconds * Fps + 1e-9);
    public static int Count(double seconds) => (int)Math.Ceiling(seconds * Fps - 1e-9);
    public static double Midpoint(int frame) => (frame + .5) / Fps;
}
