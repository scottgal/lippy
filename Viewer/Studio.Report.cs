using System.Text.Json;
using Avalonia.Controls;
using Avalonia.Media;

namespace ReadMyLips;

public partial class Studio
{
    void InitialiseReport()
    {
        var folder = Path.Combine(Root, "runs");
        var pilot = Path.Combine(Root, "data", "visual-pilot");
        const string visual = "Lip reading · silent";
        Compare.Click += (_, _) =>
        {
            Stop();
            Report.IsVisible = !Report.IsVisible;
            Workbench.IsVisible = Open.IsEnabled = Samples.IsEnabled = !Report.IsVisible;
            Reset.IsEnabled = clip != null && !Report.IsVisible;
            Compare.Content = Report.IsVisible ? "Back to clip" : "Benchmarks";
            if (!Report.IsVisible) return;
            ReportRows.Children.Clear();
            var names = Directory.Exists(folder) ? Directory.GetDirectories(folder)
                .Where(d => File.Exists(Path.Combine(d, "summary.json")))
                .Select(Path.GetFileName).OrderDescending().ToArray() : [];
            if (File.Exists(Path.Combine(pilot, "scores.json"))) names = [visual, .. names];
            Runs.ItemsSource = names;
            if (names.Length == 0)
                ReportRows.Children.Add(new TextBlock { Text = "No trials yet. Run the Benchmark project after preparing the caption corpus." });
            else { Runs.SelectedIndex = 0; LoadRun(names[0]!); }
        };
        Runs.SelectionChanged += (_, _) =>
        {
            if (Runs.SelectedItem is string run) LoadRun(run);
        };
        void LoadRun(string run)
        {
            try
            {
                if (run == visual) { ShowVisualReport(pilot); return; }
                ReportNote.Text = "Audio only · speaker-averaged word error against unverified NASA captions. Lower is better.";
                var rows = JsonSerializer.Deserialize<Result[]>(File.ReadAllText(Path.Combine(folder, run, "summary.json")))!;
                ShowReport(rows);
            }
            catch (Exception e) { Status.Text = e.Message; }
        }
    }

    void ShowVisualReport(string folder)
    {
        ReportRows.Children.Clear();
        ReportNote.Text = "Silent Auto-AVSR · pooled word error against unverified NASA captions. Abstentions count as deletions.";
        void Row(string text, bool heading = false)
        {
            var item = new TextBlock { Text = text, TextWrapping = TextWrapping.Wrap, FontSize = heading ? 14 : 16 };
            if (heading) { item.Foreground = Brush.Parse("#C3AAFF"); item.Margin = new(0, 10, 0, 0); }
            ReportRows.Children.Add(item);
        }
        var clips = JsonSerializer.Deserialize<JsonElement[]>(File.ReadAllText(Path.Combine(folder, "scores.json")))!;
        foreach (var g in clips.GroupBy(r => r.GetProperty("group").GetString()))
        {
            var total = g.Sum(r => r.GetProperty("words").GetInt32());
            var edits = g.Sum(r => r.GetProperty("edits").GetInt32());
            var missing = g.Count(r => string.IsNullOrWhiteSpace(r.GetProperty("text").GetString()));
            Row($"{g.Key?.ToUpperInvariant()}   /   {g.Count()} CLIPS", true);
            Row($"{(double)edits / total:P1} WER      {edits} edits in {total} words      {missing} abstentions");
        }
        var file = Path.Combine(folder, "review-summary.json");
        if (!File.Exists(file)) return;
        using var summary = JsonDocument.Parse(File.ReadAllText(file));
        var trials = summary.RootElement.GetProperty("clips").EnumerateArray().ToArray();
        Row($"GEMMA VISUAL REVIEW   /   {trials.Length} CLIPS", true);
        Row($"Word edits     {trials.Sum(r => r.GetProperty("baseline").GetInt32())} original   →   {trials.Sum(r => r.GetProperty("review").GetInt32())} reviewed");
        Row("CROP AGREEMENT   /   EXACT CAPTION MATCHES", true);
        foreach (var pair in summary.RootElement.GetProperty("exact_slots").EnumerateObject().Reverse())
        {
            var hit = pair.Value[0].GetInt32();
            var count = pair.Value[1].GetInt32();
            Row($"{pair.Name} of 3 crops agreed with the centre     ·     {hit} / {count} word slots matched the caption");
        }
        Row("Three crops use the same model. Agreement is a useful warning signal, not a calibrated probability.");
    }

    void ShowReport(Result[] rows)
    {
        ReportRows.Children.Clear();
        var best = rows.Where(r => r.Split == "development").MinBy(r => r.MacroWer)!.Profile;
        var scale = rows.Max(r => r.MacroWer);
        foreach (var group in rows.GroupBy(r => r.Split))
        {
            var dev = group.Key == "development";
            var label = dev ? "DEVELOPMENT" : "HELD-OUT SPEAKERS";
            ReportRows.Children.Add(new TextBlock
            {
                Classes = { "label" },
                Margin = new(0, 10, 0, 2),
                Text = $"{label}     /     {group.First().Speakers.Count} SPEAKERS     /     {group.First().Words:N0} WORDS"
            });
            foreach (var row in group)
            {
                var selected = row.Profile == best;
                var grid = new Grid { ColumnDefinitions = new("200,*,90,130,100"), ColumnSpacing = 16 };
                void Cell(Control c, int col) { Grid.SetColumn(c, col); grid.Children.Add(c); }
                Cell(new TextBlock { Text = row.Profile.ToString() }, 0);
                var color = Brush.Parse(selected ? "#8BE2D0" : "#C3AAFF");
                Cell(new ProgressBar
                {
                    Maximum = Math.Max(.01, scale),
                    Value = row.MacroWer,
                    Height = 10,
                    Foreground = color,
                    Background = Brush.Parse("#343746"),
                    VerticalAlignment = Avalonia.Layout.VerticalAlignment.Center
                }, 1);
                Cell(new TextBlock { Text = $"{row.MacroWer:P2}", Foreground = color, FontWeight = FontWeight.Bold }, 2);
                Cell(new TextBlock { Classes = { "note" }, Text = $"{row.Errors} word edits" }, 3);
                Cell(new TextBlock { Classes = { "note" }, Text = $"{row.MeanMs:N0} ms / clip" }, 4);
                ReportRows.Children.Add(grid);
            }
            if (!dev)
                foreach (var pair in group.First().Speakers)
                    ReportRows.Children.Add(new TextBlock { Classes = { "note" }, Text = pair.Key.ToUpperInvariant() + "    " + string.Join("      ", group.Select(r => $"{r.Profile}  {r.Speakers[pair.Key]:P2}")) });
        }
        ReportRows.Children.Add(new TextBlock { Foreground = Brush.Parse("#8BE2D0"), Text = $"Selected on development speakers   ·   {best}" });
        ReportRows.Children.Add(new TextBlock { Classes = { "note" }, Text = "Tiny.en is the baseline. Denoise uses FFmpeg. Padding adds 250 ms of silence at each end. Beam search compares alternative decodings. Times exclude model loading." });
    }
}
