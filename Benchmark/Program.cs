using System.Diagnostics;
using System.Text.Json;
using ReadMyLips;
using Whisper.net;

var root = Path.GetFullPath("../../../../", AppContext.BaseDirectory);
if (args is ["--player-perf", ..]) { await PlayerPerf.Run(root, args[1..]); return; }
var corpus = Path.Combine(root, "data", "corpus");
var run = Path.Combine(root, "runs", DateTime.UtcNow.ToString("yyyyMMdd-HHmmss"));
Directory.CreateDirectory(run);
var windows = JsonSerializer.Deserialize<Window[]>(File.ReadAllText(Path.Combine(corpus, "windows.json")))!;
if (windows.GroupBy(w => w.Speaker).Any(g => g.Select(w => w.Split).Distinct().Count() != 1)) throw new InvalidDataException("Speaker leakage");
var decoding = args.Contains("--decode");
var evaluation = decoding ? "confirmation" : "holdout";
windows = windows.Where(w => w.Split == "development" || w.Split == evaluation).ToArray();
var dev = windows.Where(w => w.Split == "development").ToArray();
var test = windows.Where(w => w.Split == evaluation).ToArray();
if (dev.Length == 0 || test.Length == 0) throw new InvalidDataException("Build the corpus with scripts/corpus.py");
var configs = decoding ? new[] { new Profile("tiny", false), new Profile("base", false), new Profile("base", false, true), new Profile("base", false, false, true) } : new[] { new Profile("tiny", false), new Profile("tiny", true), new Profile("base", false), new Profile("base", true) };
var results = new List<Result>();
var format = new JsonSerializerOptions { WriteIndented = true };
void Save(string file, object obj) => File.WriteAllText(Path.Combine(run, file + ".json"), JsonSerializer.Serialize(obj, format));
Save("windows", windows);
Console.WriteLine(run);
async Task Predict(Window[] batch, Profile profile)
{
    string path = Path.Combine(root, "models", $"ggml-{profile.Model}.en.bin");
    using var factory = WhisperFactory.FromPath(path);
    foreach (var w in batch)
    {
        var watch = Stopwatch.StartNew();
        var wave = Path.Combine(corpus, "audio", w.Id + ".wav");
        if (profile.Denoise || profile.Pad)
        {
            var filtered = Path.Combine(run, "filtered.wav");
            Lab.Run("ffmpeg", "-v", "error", "-y", "-i", wave, "-af", profile.Pad ? "adelay=250:all=1,apad=pad_dur=0.25" : "afftdn", filtered);
            wave = filtered;
        }
        using var processor = Lab.Decoder(factory, profile.Beam);
        using var stream = File.OpenRead(wave);
        var words = new List<string>();
        await foreach (var s in processor.ProcessAsync(stream)) words.Add(s.Text.Trim());
        var prediction = new Prediction(w, profile, string.Join(' ', words), watch.ElapsedMilliseconds);
        File.AppendAllText(Path.Combine(run, "predictions.jsonl"), JsonSerializer.Serialize(prediction) + "\n");
    }
    Console.WriteLine($"{batch[0].Split} {profile} complete");
}
void Score(string split)
{
    var predictions = File.ReadLines(Path.Combine(run, "predictions.jsonl")).Select(l => JsonSerializer.Deserialize<Prediction>(l)!).Where(p => p.Window.Split == split).ToArray();
    var rows = predictions.Select(p =>
    {
        var truth = File.ReadAllText(Path.Combine(corpus, "references", p.Window.Id + ".txt"));
        int n = Lab.Words(truth).Length;
        var rate = Lab.Score(truth, p.Text);
        return new { p.Window, p.Profile, p.Text, p.Ms, Words = n, Errors = (int)Math.Round(n * rate.Wer!.Value), rate.Cer };
    }).ToArray();
    Save(split, rows);
    foreach (var group in rows.GroupBy(r => r.Profile))
    {
        var speakers = group.GroupBy(r => r.Window.Speaker).ToDictionary(g => g.Key, g => g.Sum(r => r.Errors) / (double)g.Sum(r => r.Words));
        var result = new Result(split, group.Key, speakers.Values.Average(), group.Sum(r => r.Errors) / (double)group.Sum(r => r.Words),
            group.Sum(r => r.Words), group.Sum(r => r.Errors), group.Average(r => r.Ms), speakers);
        results.Add(result);
        Console.WriteLine(JsonSerializer.Serialize(result));
    }
    Save("summary", results);
}
foreach (var config in configs) await Predict(dev, config);
Score("development");
var winner = results.MinBy(r => r.MacroWer)!.Profile;
Save("selection", winner);
foreach (var config in new[] { configs[0], winner }.Distinct()) await Predict(test, config);
Score(evaluation);
File.Delete(Path.Combine(run, "filtered.wav"));

record Window(string Id, string Speaker, string Split, double Start, double End, int Cues);
record Prediction(Window Window, Profile Profile, string Text, long Ms);
