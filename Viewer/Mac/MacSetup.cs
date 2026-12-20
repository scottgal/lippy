#if LIPPY_MAC
using System.Diagnostics;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Layout;
using Avalonia.Media;

namespace ReadMyLips;

internal static class MacSetup
{
    // Keep a published player's writable files separate from the read-only app bundle.
    internal static readonly string Root = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
        "Library/Application Support/lippy", typeof(MacSetup).Assembly.GetName().Version!.ToString(3));

    internal static void Start(IClassicDesktopStyleApplicationLifetime desktop, string? video)
    {
        Environment.SetEnvironmentVariable("PATH", Path.Combine(Root, "bin") + ":/usr/bin:/bin:/usr/sbin:/sbin");
        Environment.SetEnvironmentVariable("PYTHONNOUSERSITE", "1");
        string marker = Path.Combine(Root, ".ready");
        string[] required = ["bin/ffmpeg", "bin/ffprobe", ".venv/bin/python",
            "models/profile/head.onnx", "models/profile/pose.onnx", "models/profile/marks.onnx", "models/profile/face.onnx",
            "models/voice/model.onnx", "models/voice/voices.bin", "models/voice/tokens.txt",
            "models/visual/lipread_ctc.int8.onnx", "models/visual/tokens.json", "models/visual/mean.npy",
            "models/visual/blaze.tflite", "models/face_landmarker.task", ".runtime/VLC.app/Contents/MacOS/lib/libvlc.dylib"];
        if (File.Exists(marker) && required.All(name => File.Exists(Path.Combine(Root, name))))
        {
            try
            {
                using var gate = File.Open(Path.Combine(Root, ".installing"), FileMode.OpenOrCreate, FileAccess.Write, FileShare.None);
                WorkerPayload.Refresh(Root, typeof(MacSetup).Assembly);
                desktop.MainWindow = new Studio(video);
                return;
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                Console.Error.WriteLine(ex);
            }
        }

        var status = new TextBlock { Text = "Allow about 2 GB of free space. Internet is needed once.",
            Foreground = Brush.Parse("#BDBBCB"), TextWrapping = TextWrapping.Wrap };
        var terms = new Button { Content = "Read model terms" };
        terms.Click += (_, _) => Process.Start(new ProcessStartInfo("/usr/bin/open")
            { ArgumentList = { "https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx" } });
        var install = new Button { Content = "Install tools", Background = Brush.Parse("#C3AAFF"),
            Foreground = Brush.Parse("#170F25"), FontWeight = FontWeight.SemiBold };
        var progress = new ProgressBar { IsIndeterminate = true, IsVisible = false, Height = 4 };
        var setup = new Window
        {
            Title = "lippy", Width = 510, SizeToContent = SizeToContent.Height, CanResize = false,
            WindowStartupLocation = WindowStartupLocation.CenterScreen, Background = Brush.Parse("#101116"),
            Content = new StackPanel
            {
                Margin = new Thickness(32), Spacing = 18, Children =
                {
                    new TextBlock { Text = "Set up lippy", FontSize = 26, FontWeight = FontWeight.Bold },
                    new TextBlock { Text = "The Auto-AVSR model is for non-commercial research only. Review its terms before installing.",
                        TextWrapping = TextWrapping.Wrap },
                    new TextBlock { Text = "Download Python, video tools, local voices and lip reading models to this Mac. Recordings stay on this Mac. Normal playback uses visual evidence only.",
                        TextWrapping = TextWrapping.Wrap },
                    status, progress,
                    new StackPanel { Orientation = Orientation.Horizontal, Spacing = 12, Children = { install, terms } }
                }
            }
        };
        desktop.MainWindow = setup;
        var cancel = new CancellationTokenSource();
        setup.Closed += (_, _) => cancel.Cancel();
        install.Click += async (_, _) =>
        {
            install.IsEnabled = false;
            progress.IsVisible = true;
            try
            {
                status.Text = "Preparing…";
                await Install(new Progress<string>(line => status.Text = line), cancel.Token);
                if (cancel.IsCancellationRequested) return;
                if (required.Any(name => !File.Exists(Path.Combine(Root, name))))
                    throw new IOException("A runtime file is missing.");
                File.WriteAllText(marker, "ready");
                desktop.MainWindow = new Studio(video);
                desktop.MainWindow.Show();
                setup.Close();
            }
            catch (Exception ex)
            {
                if (cancel.IsCancellationRequested) return;
                Console.Error.WriteLine(ex);
                if (desktop.Args is ["--install-research-tools"]) { desktop.Shutdown(1); return; }
                status.Text = $"Setup stopped. {ex.Message}";
                progress.IsVisible = false;
                install.IsEnabled = true;
                install.Content = "Retry";
            }
        };
        // Explicit opt-in for unattended installation and release smoke tests.
        if (desktop.Args is ["--install-research-tools"])
            setup.Opened += (_, _) => install.RaiseEvent(new Avalonia.Interactivity.RoutedEventArgs(Button.ClickEvent));
    }

    static async Task Install(IProgress<string> progress, CancellationToken cancel)
    {
        Directory.CreateDirectory(Path.Combine(Root, "workers"));
        using var gate = File.Open(Path.Combine(Root, ".installing"), FileMode.OpenOrCreate, FileAccess.Write, FileShare.None);
        var assembly = typeof(MacSetup).Assembly;
        File.Delete(Path.Combine(Root, ".ready"));
        WorkerPayload.Refresh(Root, assembly);
        foreach (var name in assembly.GetManifestResourceNames().Where(n =>
                     n.StartsWith("payload.", StringComparison.Ordinal) &&
                     !n.StartsWith("payload.workers/", StringComparison.Ordinal)))
        {
            using var input = assembly.GetManifestResourceStream(name)!;
            using var output = File.Create(Path.Combine(Root, name["payload.".Length..]));
            await input.CopyToAsync(output, cancel);
        }
        var info = new ProcessStartInfo("/bin/bash")
        {
            ArgumentList = { "install.sh" }, WorkingDirectory = Root, UseShellExecute = false,
            RedirectStandardError = true, RedirectStandardOutput = true
        };
        using var process = Process.Start(info)!;
        using var registration = cancel.Register(() => { if (!process.HasExited) process.Kill(true); });
        var errors = process.StandardError.ReadToEndAsync();
        while (await process.StandardOutput.ReadLineAsync() is { } line) progress.Report(line);
        await process.WaitForExitAsync();
        if (process.ExitCode == 0) return;
        var log = await errors;
        await File.WriteAllTextAsync(Path.Combine(Root, "setup.log"), log);
        throw new IOException("Check your connection and free space. Details in " + Path.Combine(Root, "setup.log"));
    }
}
#endif
