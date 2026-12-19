using Microsoft.Data.Sqlite;
using ReadMyLips;

public class LabTests
{
    [Fact]
    public void Scores()
    {
        Assert.Equal(0, Lab.Score("Don't PANIC!", "don’t panic").Wer);
        Assert.Equal(.25, Lab.Score("I saw a coat", "I saw a boat").Wer);
        Assert.Equal(.25, Lab.Score("coat", "boat").Cer);
        Assert.Equal(1, Lab.Score("hello", "").Wer);
        Assert.Equal(2, Lab.Score("yes", "yes yes yes").Wer);
        Assert.True(Lab.Score("", "words").FalseSpeech);
        Assert.Null(Lab.Score("", "").Wer);
    }

    [Fact]
    public void CommitmentIsWriteOnce()
    {
        var file = Path.GetTempFileName();
        try
        {
            var journal = new Journal(file);
            void Save() => journal.Commit("clip", new("test", 1, false), new(0, 1), [], "unknown");
            Save();
            Assert.Throws<SqliteException>(Save);
            journal.Record("clip", Lab.Score("hello", "unknown"));
            Assert.Throws<SqliteException>(() => journal.Record("clip", Lab.Score("hello", "hello")));
        }
        finally { File.Delete(file); }
    }

    [Theory]
    [InlineData("Silent", "Bicubic")]
    [InlineData("Freeze video", "Sharpen")]
    [InlineData("Reverse video", "Denoise")]
    [InlineData("No evidence", "None")]
    public void IsolatesStreams(string control, string filter)
    {
        var dir = Directory.CreateTempSubdirectory();
        string At(string name) => Path.Combine(dir.FullName, name);
        try
        {
            Lab.Run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25", "-f", "lavfi", "-i", "sine=frequency=400", "-t", "1", At("clip.mp4"));
            var clip = Lab.Probe(At("clip.mp4"));
            Assert.True(clip.Audio);
            Lab.Prepare(clip, new(0, .8, Zoom: 2, Width: 64, Fps: 10, Hz: 4000, Restoration: filter, Control: control, CompareAudio: true), dir.FullName);
            Assert.Equal(control is not ("Silent" or "No evidence"), File.Exists(At("audio.wav")));
            if (control == "No evidence") { Assert.False(File.Exists(At("visual.mp4"))); return; }
            var result = Lab.Probe(At("visual.mp4"));
            Assert.False(result.Audio);
            Assert.InRange(result.Duration, .7, .91);
            Lab.Frame(result.File, .2, At("still.png"));
            Assert.True(File.Exists(At("still.png")));
        }
        finally { dir.Delete(true); }
    }
}
