using Avalonia.Controls;
using Avalonia.Media;
using System.Diagnostics;

namespace ReadMyLips;

public partial class Studio
{
    async Task ReviewSilent(bool useContext, bool cubic = false)
    {
        Stop();

        var python = Environment.GetEnvironmentVariable("RML_PYTHON") ?? Path.Combine(Root, ".venv", "bin", "python");
        Status.Text = useContext ? "Comparing three silent crops and reviewing disputed words with local Gemma…" : "Comparing three silent mouth crops…";
        var clock = Stopwatch.StartNew();
        var words = await Task.Run(() => VisualReview.Inspect(python, Path.Combine(Root, "workers", "visual_review.py"), FileAt("visual.mp4"), useContext, cubic: cubic));
        var baseline = string.Join(" ", words.Select(w => w.Word));
        if (cubic)
        {
            AddReading(new("Bicubic", baseline, clock.ElapsedMilliseconds, "Auto-AVSR CTC · bicubic mouth alignment", words));
            Cubic.IsEnabled = false;
            return;
        }
        var original = readings.FirstOrDefault(r => r.Source == "Visual");
        if (original != null && original.Text != baseline) throw new InvalidOperationException("Base reading changed. Start a fresh trial.");
        if (original == null) AddReading(new("Visual", baseline, clock.ElapsedMilliseconds, "Auto-AVSR CTC", words));
        if (useContext) AddReading(new("Review", VisualReview.Join(words), clock.ElapsedMilliseconds, "Gemma 4 E2B · visual context", words));
        else if (original != null) readings[readings.IndexOf(original)] = original with { Evidence = words };
        Review.IsEnabled = ContextReview.IsEnabled = Visual.IsEnabled = false;
        var disputed = words.Where(w => w.Votes < 3).ToArray();
        var clear = words.Length - disputed.Length;
        ReviewSummary.Text = words.Length == 0 ? "No reading · insufficient visual evidence" : $"{clear}/{words.Length} words stable across all three crops. Check disagreements below.";
        ReviewSummary.IsVisible = true;
        foreach (var w in disputed)
        {
            var decision = w.Choice switch { null => "", -1 => " · unclear", _ => " → " + (w.Selected == "" ? "omit" : w.Selected) };
            var text = $"{w.Frame / 25d:0.00}s   {w.Votes}/3    {w.Display}{decision}";
            var button = new Button
            {
                Content = new TextBlock { Text = text, TextWrapping = TextWrapping.Wrap, Foreground = Brush.Parse("#FFCE88") },
                HorizontalAlignment = Avalonia.Layout.HorizontalAlignment.Stretch,
                HorizontalContentAlignment = Avalonia.Layout.HorizontalAlignment.Left
            };
            button.Click += async (_, _) => await Guard(() => ShowClip(FileAt("visual.mp4"), "SILENT", Math.Max(0, w.Frame / 25d - .25)));
            Choices.Children.Add(button);
        }
        Avalonia.Threading.Dispatcher.UIThread.Post(() => SideScroll.ScrollToEnd(), Avalonia.Threading.DispatcherPriority.Background);
        Status.Text = useContext ? "Only mouth images and visual text went to Gemma. Unclear choices retain the original word." : "Select a disputed word to inspect its frames.";
    }
}
