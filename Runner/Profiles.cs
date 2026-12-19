namespace ReadMyLips;

public record Profile(string Model, bool Denoise, bool Beam = false, bool Pad = false)
{
    public override string ToString() => (Model == "tiny" ? "Tiny.en" : "Base.en") +
        (Denoise ? " + denoise" : Beam ? " + beam" : Pad ? " + padding" : "");
}
public record Result(string Split, Profile Profile, double MacroWer, double CorpusWer, int Words, int Errors, double MeanMs, Dictionary<string, double> Speakers);
