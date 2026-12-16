$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
function New-DS2AppIcon([int]$Pixels,[string]$LeafName){
    $canvas=[System.Drawing.Bitmap]::new($Pixels,$Pixels,[System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $g=[System.Drawing.Graphics]::FromImage($canvas)
    $g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.ScaleTransform($Pixels/256.0,$Pixels/256.0)
    $bg=[System.Drawing.Drawing2D.LinearGradientBrush]::new([System.Drawing.Rectangle]::new(0,0,256,256),[System.Drawing.Color]::FromArgb(22,59,73),[System.Drawing.Color]::FromArgb(3,10,18),55)
    $g.FillRectangle($bg,0,0,256,256)
    $cyan=[System.Drawing.Color]::FromArgb(103,239,248)
    $fine=[System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(76,146,159),2)
    $pen=[System.Drawing.Pen]::new($cyan,7)
    $g.DrawEllipse($fine,25,25,206,206)
    foreach($a in 0,90,180,270){$g.DrawArc($pen,38,38,180,180,$a+8,74)}
    $silver=[System.Drawing.Drawing2D.LinearGradientBrush]::new([System.Drawing.Rectangle]::new(0,62,256,132),[System.Drawing.Color]::FromArgb(249,253,255),$cyan,80)
    foreach($x in 89,136){
        $g.FillPolygon($silver,[System.Drawing.Point[]]@([System.Drawing.Point]::new($x,76),[System.Drawing.Point]::new(($x+30),62),[System.Drawing.Point]::new(($x+30),180),[System.Drawing.Point]::new($x,194)))
        $g.DrawLine($fine,($x+4),80,($x+4),182)
    }
    $canvas.Save((Join-Path $PSScriptRoot $LeafName),[System.Drawing.Imaging.ImageFormat]::Png)
    foreach($item in $fine,$pen,$silver,$bg,$g,$canvas){$item.Dispose()}
}
New-DS2AppIcon 120 'Icon60@2x.png'
New-DS2AppIcon 180 'Icon60@3x.png'
New-DS2AppIcon 152 'Icon76@2x~ipad.png'
New-DS2AppIcon 167 'Icon83.5@2x~ipad.png'
