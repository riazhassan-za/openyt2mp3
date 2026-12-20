# Draws the app icon: a white floppy disk on a black rounded tile - the same style as OpenVNCViewer's icon. Every size is
# drawn separately rather than scaled down, so the small ones stay sharp.
#
#     powershell -STA -File tools\make-icon.ps1 -OutDir <folder>
#
# Then copy <folder>\app.ico over app.ico, and <folder>\icon-256.png over
# assets\icon.png (the README logo).
param([string]$OutDir)
Add-Type -AssemblyName PresentationCore, WindowsBase
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force $OutDir | Out-Null

$White = [System.Windows.Media.Brushes]::White
$Black = [System.Windows.Media.Brushes]::Black
function P($x, $y) { New-Object System.Windows.Point $x, $y }
function Box($x, $y, $width, $height) { New-Object System.Windows.Rect $x, $y, $width, $height }
function Pen($brush, $width) {
    $p = New-Object System.Windows.Media.Pen $brush, $width
    $p.StartLineCap = 'Round'; $p.EndLineCap = 'Round'; $p.LineJoin = 'Round'; $p
}
function Poly([System.Windows.Point[]]$points) {
    $g = New-Object System.Windows.Media.StreamGeometry
    $ctx = $g.Open()
    $ctx.BeginFigure($points[0], $true, $true)
    $ctx.PolyLineTo([System.Windows.Point[]]$points[1..($points.Length - 1)], $true, $true)
    $ctx.Close(); $g
}

function Render([int]$size) {
    $v = New-Object System.Windows.Media.DrawingVisual
    $dc = $v.RenderOpen()
    # Design space is 1024 x 1024.
    $dc.PushTransform((New-Object System.Windows.Media.ScaleTransform ($size / 1024), ($size / 1024)))
    # Below 32 px the outlines would blur together, so they get heavier.
    $weight = if ($size -lt 32) { 1.3 } else { 1.0 }
    $stroke = 58 * $weight

    # Black rounded tile
    $dc.DrawRoundedRectangle($Black, $null, (Box 32 32 960 960), 210, 210)

    # Disk body, with the top-right corner cut off
    $dc.DrawGeometry($null, (Pen $White $stroke),
        (Poly @((P 160 160), (P 734 160), (P 864 290), (P 864 864), (P 160 864))))

    # Metal shutter at the top, with its window
    $dc.DrawRoundedRectangle($null, (Pen $White $stroke), (Box 310 160 360 200), 18, 18)
    $dc.DrawRectangle($White, $null, (Box 540 210 70 100))

    # Label at the bottom
    $dc.DrawRoundedRectangle($null, (Pen $White $stroke), (Box 260 460 504 404), 30, 30)

    $dc.Pop(); $dc.Close()
    $bmp = New-Object System.Windows.Media.Imaging.RenderTargetBitmap $size, $size, 96, 96, ([System.Windows.Media.PixelFormats]::Pbgra32)
    $bmp.Render($v)
    $enc = New-Object System.Windows.Media.Imaging.PngBitmapEncoder
    $enc.Frames.Add([System.Windows.Media.Imaging.BitmapFrame]::Create($bmp))
    $ms = New-Object System.IO.MemoryStream
    $enc.Save($ms)
    $bytes = $ms.ToArray()
    [System.IO.File]::WriteAllBytes((Join-Path $OutDir "icon-$size.png"), $bytes)
    $bytes
}

$sizes = 16, 20, 24, 32, 40, 48, 64, 128, 256
$pngs = @{}
foreach ($s in $sizes) { $pngs[$s] = [byte[]](Render $s) }
[void](Render 1024)

# Pack PNG frames into an .ico (PNG-compressed entries are supported since Vista).
$ms = New-Object System.IO.MemoryStream
$bw = New-Object System.IO.BinaryWriter $ms
$bw.Write([uint16]0); $bw.Write([uint16]1); $bw.Write([uint16]$sizes.Count)
$offset = 6 + 16 * $sizes.Count
foreach ($s in $sizes) {
    $dim = if ($s -ge 256) { 0 } else { $s }
    $bw.Write([byte]$dim); $bw.Write([byte]$dim); $bw.Write([byte]0); $bw.Write([byte]0)
    $bw.Write([uint16]1); $bw.Write([uint16]32)
    $bw.Write([uint32]$pngs[$s].Length); $bw.Write([uint32]$offset)
    $offset += $pngs[$s].Length
}
foreach ($s in $sizes) { $bw.Write($pngs[$s]) }
$bw.Flush()
[System.IO.File]::WriteAllBytes((Join-Path $OutDir 'app.ico'), $ms.ToArray())
"wrote app.ico ($($ms.Length) bytes, sizes: $($sizes -join ', '))"
