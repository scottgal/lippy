#if DEBUG
using Avalonia.Headless;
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
    public static void Main(string[] args)
    {
        var builder = AppBuilder.Configure<App>();
        if (args.Any(a => a.StartsWith("--ux-", StringComparison.Ordinal)))
        {
#if DEBUG
            builder.UseSkia().UseHeadless(new AvaloniaHeadlessPlatformOptions { UseHeadlessDrawing = false })
                .UseUITesting(o => o.Log = Console.WriteLine)
                .StartWithClassicDesktopLifetime(args);
#else
            Console.Error.WriteLine("Use a Debug build for headless UI tests.");
            Environment.ExitCode = 2;
#endif
            return;
        }
        builder.UsePlatformDetect().StartWithClassicDesktopLifetime(args);
    }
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
