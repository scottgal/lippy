using Avalonia;
using Avalonia.Controls;
using Avalonia.Layout;
using Avalonia.Media;
using Avalonia.Media.Imaging;

namespace ReadMyLips;

public sealed class MouthInset : Border
{
    readonly Image image = new() { Width = 192, Height = 96, Stretch = Stretch.Uniform, IsVisible = false };
    readonly TextBlock label = new() { Margin = new Thickness(9, 5), FontSize = 13, FontWeight = FontWeight.SemiBold };
    static readonly IBrush Mint = Brush.Parse("#98F2C7"), Amber = Brush.Parse("#FFCD77");
    byte[]? current;

    public MouthInset()
    {
        IsHitTestVisible = IsVisible = false;
        HorizontalAlignment = HorizontalAlignment.Right;
        VerticalAlignment = VerticalAlignment.Top;
        Margin = new Thickness(16);
        CornerRadius = new CornerRadius(9);
        ClipToBounds = true;
        Background = Brush.Parse("#EB101116");
        Child = new StackPanel { Children = { image, label } };
    }

    internal bool HasImage => image.Source != null;
    internal string? Caption => label.Text;

    internal void Show(MouthSample? sample, int frame = 0)
    {
        var data = sample?.Images.ElementAtOrDefault(frame % PlaybackClock.SampleFrames);
        IsVisible = sample != null;
        if (sample != null)
        {
            label.Text = sample.Label;
            label.Foreground = sample.CanRead ? Mint : Amber;
        }
        if (ReferenceEquals(data, current)) return;
        current = data;
        var old = image.Source as Bitmap;
        image.IsVisible = data != null;
        if (data == null) image.Source = null;
        else
        {
            using var stream = new MemoryStream(data, false);
            image.Source = new Bitmap(stream);
        }
        old?.Dispose();
    }
}
