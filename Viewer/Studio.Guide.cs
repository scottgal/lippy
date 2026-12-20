using Avalonia;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Layout;
using Avalonia.Media;
using Avalonia.Media.Imaging;
using Avalonia.Platform;

namespace ReadMyLips;

public partial class Studio
{
    static Stream GuideFile(string name) => AssetLoader.Open(new Uri("avares://Viewer/Guide/" + name));
    readonly Dictionary<string, Bitmap> guideImages = new();

    void InitialiseGuide()
    {
        Help.Click += (_, _) => ToggleGuide();
        CloseGuide.Click += (_, _) => ToggleGuide();
        KeyDown += (_, e) =>
        {
            if (e.Key == Key.F1 || (GuidePage.IsVisible && e.Key == Key.Escape))
            {
                ToggleGuide();
                e.Handled = true;
            }
            else if (e.Key == Key.Escape && Library.IsVisible) Library.IsVisible = false;
        };
        Closed += (_, _) =>
        {
            foreach (var image in guideImages.Values) image.Dispose();
        };
    }

    void ToggleGuide()
    {
        if (GuidePage.IsVisible)
        {
            GuidePage.IsVisible = false;
            StudioPage.IsVisible = true;
            Help.Focus();
            return;
        }
        if (timer.IsEnabled)
        {
            Stop();
            _ = Preview();
        }
        if (Topics.Children.Count == 0)
        {
            using var reader = new StreamReader(GuideFile("Manual.md"));
            // The same Markdown file works offline in the app and in the repository.
            var chapters = reader.ReadToEnd().ReplaceLineEndings("\n").Split("\n## ").Skip(1);
            foreach (var chapter in chapters)
            {
                var lines = chapter.Split('\n', StringSplitOptions.RemoveEmptyEntries);
                if (!lab && lines[0] is "Set up a trial" or "Compare readings" or "Check a prediction" or "Compare voices (source build)") continue;
                var button = new Button
                {
                    Name = $"Topic{Topics.Children.Count + 1}",
                    Content = lines[0], HorizontalAlignment = HorizontalAlignment.Stretch,
                    HorizontalContentAlignment = HorizontalAlignment.Left
                };
                button.Click += (_, _) => ShowChapter(button, lines);
                Topics.Children.Add(button);
                if (Topics.Children.Count == 1) ShowChapter(button, lines);
            }
        }
        StudioPage.IsVisible = false;
        GuidePage.IsVisible = true;
        CloseGuide.Focus();
    }

    void ShowChapter(Button selected, string[] lines)
    {
        foreach (var button in Topics.Children.OfType<Button>())
        {
            button.Classes.Set("primary", button == selected);
            if (button == selected) button.ClearValue(Button.BackgroundProperty);
            else button.Background = Brushes.Transparent;
        }
        Article.Children.Clear();
        var paragraphs = Article;
        foreach (var line in lines)
        {
            if (line.StartsWith("!["))
            {
                var split = line.IndexOf("](", StringComparison.Ordinal);
                var file = line[(split + 2)..^1];
                if (!guideImages.TryGetValue(file, out var bitmap))
                {
                    using var stream = GuideFile(file);
                    guideImages[file] = bitmap = new Bitmap(stream);
                }
                var image = new Image { Source = bitmap, Stretch = Stretch.Uniform, MaxWidth = bitmap.Size.Width };
                Avalonia.Automation.AutomationProperties.SetName(image, line[2..split]);
                var crop = new Border
                {
                    Child = image, CornerRadius = new CornerRadius(8), ClipToBounds = true,
                    HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Top
                };
                // Put portrait captures beside the steps so both stay visible on small screens.
                if (bitmap.Size.Height >= 280 && bitmap.Size.Width < 400)
                {
                    var row = new Grid { ColumnDefinitions = new ColumnDefinitions("0.95*,1.05*"), ColumnSpacing = 22 };
                    paragraphs = new StackPanel { Spacing = 16 };
                    Grid.SetColumn(paragraphs, 1);
                    row.Children.Add(crop);
                    row.Children.Add(paragraphs);
                    Article.Children.Add(row);
                }
                else Article.Children.Add(crop);
                continue;
            }
            var heading = line == lines[0];
            var sub = line.StartsWith("### ");
            paragraphs.Children.Add(new TextBlock
            {
                Text = sub ? line[4..] : line, TextWrapping = TextWrapping.Wrap,
                FontWeight = heading || sub ? FontWeight.SemiBold : FontWeight.Normal,
                FontSize = heading ? 26 : sub ? 18 : 16, LineHeight = heading ? 34 : 24,
                Foreground = Brush.Parse(heading ? "#FFFFFF" : sub ? "#C3AAFF" : "#D7D9E4")
            });
        }
        GuideScroll.Offset = default;
    }
}
