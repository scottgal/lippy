using System.Text.Json;

namespace ReadMyLips;

public partial class Studio
{
    static readonly Dictionary<string,string> Collections = new()
    {
        ["roman"] = "NASA · Roman telescope",
        ["obama"] = "Barack Obama · Weekly address",
        ["biden"] = "Joe Biden · Address to the nation",
        ["trudeau"] = "Justin Trudeau · Eid message",
        ["starmer"] = "Keir Starmer & Donald Trump · Chequers",
        ["oval"] = "Trump & Zelenskyy · Oval Office",
        ["sept"] = "Trump & Zelenskyy · September 2019",
        ["august"] = "Trump & Zelenskyy · August 2025",
        ["uk"] = "UK & US · Joint press conference",
        ["barbados"] = "Kamala Harris & Mia Mottley",
        ["singapore"] = "Kamala Harris & Lee Hsien Loong",
        ["canada"] = "Joe Biden & Justin Trudeau",
        ["australia"] = "Donald Trump & Malcolm Turnbull",
        ["sanders"] = "Sarah Sanders · Press briefing",
        ["un"] = "Donald Trump · UN General Assembly",
        ["clinton"] = "Barack Obama & Bill Clinton",
        ["biden-farewell"] = "Joe Biden · Farewell address",
        ["webb"] = "NASA · Webb telescope",
        ["nisar"] = "NASA · NISAR",
        ["dart"] = "NASA · DART",
        ["atom"] = "NASA · Aircraft interviews"
    };

    record SampleItem(string Id, string View)
    {
        public override string ToString() => View.Length == 0 ? Id : $"{Id[(Id.LastIndexOf('-')+1)..]}   ·   {View}";
    }

    void InitialiseLibrary()
    {
        var path = Path.Combine(SamplesDir, "visibility.json");
        var views = File.Exists(path) ? JsonSerializer.Deserialize<Dictionary<string,string>>(File.ReadAllText(path))! : [];
        var order = Collections.Keys.ToList();
        var groups = Samples.Items.OfType<string>().GroupBy(id =>
        {
            var i = id.LastIndexOf('-');
            return i > 0 && int.TryParse(id[(i+1)..], out _) ? id[..i] : "other";
        }).OrderBy(group => Collections.ContainsKey(group.Key) ? order.IndexOf(group.Key) : int.MaxValue).ToArray();
        Sample.Click += async (_, _) =>
        {
            Library.IsVisible = !Library.IsVisible;
            if (Library.IsVisible && timer.IsEnabled) { Stop(); await Preview(); }
        };
        Collection.ItemsSource = groups.Select(g => Collections.GetValueOrDefault(g.Key,"Other clips") + $"  ({g.Count()})").ToArray();
        Collection.SelectionChanged += (_, _) =>
        {
            if (Collection.SelectedIndex < 0) return;
            var group = groups[Collection.SelectedIndex];
            Example.ItemsSource = group.Select(id => new SampleItem(id, group.Key == "other" ? "" : views.GetValueOrDefault(id,"")))
                .OrderByDescending(item => item.View == "One prominent face").ToArray();
            Example.SelectedIndex = 0;
        };
        if (groups.Length > 0) Collection.SelectedIndex = 0;
        LoadSample.Click += async (_, _) =>
        {
            if (Example.SelectedItem is not SampleItem item) return;
            Library.IsVisible = false;
            Samples.SelectedIndex = -1;
            await Guard(() => LoadFile(Path.Combine(SamplesDir,"video",item.Id+".mp4"),item.Id));
        };
    }
}
