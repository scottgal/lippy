using Avalonia;
using Avalonia.Controls;
using Avalonia.Media;

namespace ReadMyLips;

internal sealed record FaceTrack(int Width, int Height, int[][][] Frames, int[] Mesh, int[] Outline, int[] Lips);

public sealed class FaceOverlay : Control
{
    static readonly Pen MeshPen = new(Brush.Parse("#566AE2FF"), .85);
    static readonly Pen ContourPen = new(Brush.Parse("#C087FFF5"), 1.1);
    static readonly Pen LipShadow = new(Brush.Parse("#985A1E46"), 3);
    static readonly Pen LipPen = new(Brush.Parse("#FF8691"), 1.6);
    static readonly IBrush Dot = Brush.Parse("#FFE5D9");
    FaceTrack? track;
    int frame;
    internal bool HasFaces => track != null && track.Frames[frame].Length > 0;

    internal void Show(FaceTrack? data, int index)
    {
        if (data == null || index < 0 || index >= data.Frames.Length) { data = null; index = 0; }
        if (track == data && index == frame) return;
        track = data;
        frame = index;
        InvalidateVisual();
    }

    public override void Render(DrawingContext context)
    {
        if (track == null || !HasFaces) return;
        var scale = Math.Min(Bounds.Width / track.Width, Bounds.Height / track.Height);
        var x = (Bounds.Width - track.Width * scale) / 2;
        var y = (Bounds.Height - track.Height * scale) / 2;
        foreach (var coordinates in track.Frames[frame])
        {
            var points = new Point[coordinates.Length / 2];
            for (int i = 0; i < points.Length; i++)
                points[i] = new(x + scale * coordinates[i*2] / 16, y + scale * coordinates[i*2+1] / 16);

            StreamGeometry PathFor(int[] edges)
            {
                var path = new StreamGeometry();
                using var g = path.Open();
                for (int i = 0; i < edges.Length; i += 2)
                {
                    g.BeginFigure(points[edges[i]], false);
                    g.LineTo(points[edges[i+1]]);
                    g.EndFigure(false);
                }
                return path;
            }

            var width = Math.Abs(points[454].X - points[234].X);
            if (width >= 80)
            {
                using var fade = context.PushOpacity(Math.Min(1, width / 165));
                context.DrawGeometry(null, MeshPen, PathFor(track.Mesh));
            }
            context.DrawGeometry(null, ContourPen, PathFor(track.Outline));
            var lips = PathFor(track.Lips);
            context.DrawGeometry(null, LipShadow, lips);
            context.DrawGeometry(null, LipPen, lips);
            foreach (int i in new[] { 61, 291, 13, 14 })
                context.DrawEllipse(Dot, null, points[i], 1.5, 1.5);
        }
    }
}
