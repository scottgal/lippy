#if DEBUG
using Mostlylucid.Avalonia.UITesting;
#endif
using Avalonia;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Themes.Fluent;
using Avalonia.Styling;

namespace ReadMyLips;

public class App : Application
{
    [STAThread]
    public static void Main(string[] args) => AppBuilder.Configure<App>().UsePlatformDetect()
#if DEBUG
        .UseUITesting(o => o.Log = Console.WriteLine)
#endif
        .StartWithClassicDesktopLifetime(args);
    public override void Initialize()
    {
        // Finder launches apps with a minimal PATH. Include Homebrew for FFmpeg and ffprobe.
        if (OperatingSystem.IsMacOS())
            Environment.SetEnvironmentVariable("PATH", Environment.GetEnvironmentVariable("PATH") + ":/opt/homebrew/bin:/usr/local/bin");
        RequestedThemeVariant = ThemeVariant.Dark;
        Styles.Add(new FluentTheme());
    }
    public override void OnFrameworkInitializationCompleted()
    {
        if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
        {
            string? video = desktop.Args is [var path] && File.Exists(path) ? path : null;
#if LIPPY_MAC
            MacSetup.Start(desktop, video);
#else
            desktop.MainWindow = new Studio(video);
#endif
        }
        base.OnFrameworkInitializationCompleted();
    }
}
