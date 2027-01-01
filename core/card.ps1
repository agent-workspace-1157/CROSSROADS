# Draws the messages on the desktop of Windows: small white glass cards of our own.
# core/desk.py starts it once, hidden. Each line on its input is one card as JSON. A press on a card writes its place to the output.
Set-StrictMode -Off
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class CrWin {
  [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr w, int i);
  [DllImport("user32.dll")] static extern int SetWindowLong(IntPtr w, int i, int v);
  [DllImport("shell32.dll")] static extern int SHQueryUserNotificationState(out int s);
  // Never takes the keyboard, and is not in the list of Alt+Tab.
  public static void Quiet(IntPtr w) { SetWindowLong(w, -20, GetWindowLong(w, -20) | 0x08000000 | 0x80); }
  // 5: Windows takes messages now. Everything else is a full screen, a locked screen or a time of quiet.
  public static bool Free() { int s; return SHQueryUserNotificationState(out s) != 0 || s == 5; }
}
'@

$signs = @{
  message  = '<Path Data="M 3,4 H 19 A 2,2 0 0 1 21,6 V 14 A 2,2 0 0 1 19,16 H 10 L 5,20 V 16 H 3 A 2,2 0 0 1 1,14 V 6 A 2,2 0 0 1 3,4 Z" Stroke="Black" StrokeThickness="1.5" StrokeLineJoin="Round"/>'
  question = '<Grid><Ellipse Width="20" Height="20" Stroke="Black" StrokeThickness="1.5"/><TextBlock Text="?" FontSize="14" FontWeight="SemiBold" Foreground="Black" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-1,0,0"/></Grid>'
  notice   = '<Canvas Width="22" Height="22"><Path Data="M 4,5 H 18 V 16 L 14,20 H 4 Z M 14,20 V 16 H 18 M 7,11 H 15 M 7,14 H 12" Stroke="Black" StrokeThickness="1.4" StrokeLineJoin="Round"/><Ellipse Canvas.Left="8.5" Canvas.Top="2" Width="5" Height="5" Fill="Black"/></Canvas>'
  lost     = '<Canvas Width="22" Height="22"><Path Data="M 6,3 V 12 M 16,3 V 12 M 5,12 H 17 M 6,12 V 19 M 16,12 V 19 M 6,4 H 16 M 6,8 H 16" Stroke="Black" StrokeThickness="1.5" StrokeLineJoin="Round" StrokeStartLineCap="Round" StrokeEndLineCap="Round"/></Canvas>'
  done     = '<Canvas Width="30" Height="30" Margin="-4"><Path Data="M 15,1.5 C 18,0.8 19.5,3.2 22,3.8 C 25,4.4 27.2,6.4 26.8,9.4 C 26.5,12 29,13.6 28.3,16.6 C 27.7,19.2 25.6,20 25,22.6 C 24.3,25.6 21.6,26.6 19,26.3 C 16.6,26.1 15.6,28.6 12.6,28.2 C 9.8,27.8 9.3,25.5 6.8,24.6 C 3.8,23.6 2.3,21.4 3,18.6 C 3.5,16.2 1,14.6 1.8,11.6 C 2.5,9.1 4.9,8.8 5.9,6.4 C 7.1,3.5 9.4,2.5 11.8,3 C 13.2,3.2 13.8,1.8 15,1.5 Z"><Path.Fill><RadialGradientBrush GradientOrigin="0.35,0.3"><GradientStop Color="#D99A80" Offset="0"/><GradientStop Color="#B5654C" Offset="0.75"/><GradientStop Color="#9C523C" Offset="1"/></RadialGradientBrush></Path.Fill></Path><Ellipse Canvas.Left="6.5" Canvas.Top="6.5" Width="17" Height="17" Stroke="#8E4733" StrokeThickness="1"/><Path Data="M 11,11 L 19,19 M 19,11 L 11,19" Stroke="#FBEDE6" StrokeThickness="2" StrokeStartLineCap="Round" StrokeEndLineCap="Round"/></Canvas>'
}
$dots = @{ working = '#3E9E5F'; quiet = '#E0A12B'; lost = '#CF4436'; off = '#A8A8A8'; free = 'Transparent' }

$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
  WindowStyle="None" AllowsTransparency="True" Background="Transparent" ShowInTaskbar="False" ShowActivated="False" Focusable="False" Topmost="True" ResizeMode="NoResize"
  SizeToContent="Height" Width="396" Left="-5000" Opacity="0" FontFamily="Segoe UI" UseLayoutRounding="True" TextOptions.TextFormattingMode="Display" Title="CROSSROADS" Cursor="Hand">
  <Border x:Name="Card" Margin="18" CornerRadius="18" BorderThickness="1">
    <Border.Effect><DropShadowEffect BlurRadius="20" ShadowDepth="4" Direction="270" Opacity="0.24" Color="#4A4030"/></Border.Effect>
    <Border.BorderBrush><LinearGradientBrush StartPoint="0,0" EndPoint="0,1"><GradientStop Color="#DADADA" Offset="0"/><GradientStop Color="#F4F1EA" Offset="1"/></LinearGradientBrush></Border.BorderBrush>
    <Border.Background><LinearGradientBrush StartPoint="0,0" EndPoint="0,1"><GradientStop Color="#F9F2F2F2" Offset="0"/><GradientStop Color="#FBFAFAFA" Offset="0.35"/><GradientStop Color="#FDFFFFFF" Offset="1"/></LinearGradientBrush></Border.Background>
    <Border CornerRadius="17" BorderThickness="1.5">
      <Border.BorderBrush><LinearGradientBrush StartPoint="0,0" EndPoint="0,1"><GradientStop Color="#66FFFFFF" Offset="0"/><GradientStop Color="#FFFFFFFF" Offset="1"/></LinearGradientBrush></Border.BorderBrush>
      <Grid Margin="15,10,9,14">
        <Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="Auto"/></Grid.RowDefinitions>
        <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
          <StackPanel.Resources><Style TargetType="TextBlock"><Setter Property="FontSize" Value="10.5"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Foreground" Value="Black"/></Style></StackPanel.Resources>
          <TextBlock Text="C&#x200A;R&#x200A;"/>
          <Grid><TextBlock Text="O"/><Path Data="M 0,0 L 9,9 M 9,0 L 0,9" Width="9" Height="9" Stroke="Black" StrokeThickness="0.75" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="-1,1,-1,0"/></Grid>
          <TextBlock Text="&#x200A;S&#x200A;S&#x200A;R&#x200A;O&#x200A;A&#x200A;D&#x200A;S"/>
        </StackPanel>
        <Border x:Name="Close" HorizontalAlignment="Right" Width="24" Height="24" CornerRadius="12" Background="#01FFFFFF" ToolTip="Close">
          <Path Data="M 0,0 L 8,8 M 8,0 L 0,8" Stroke="Black" StrokeThickness="1.3" Width="8" Height="8" HorizontalAlignment="Center" VerticalAlignment="Center"/></Border>
        <Grid Grid.Row="1" Margin="0,8,8,0">
          <Grid.ColumnDefinitions><ColumnDefinition Width="Auto"/><ColumnDefinition Width="*"/></Grid.ColumnDefinitions>
          <Border x:Name="Sign" Width="24" VerticalAlignment="Top" Margin="1,1,13,0"/>
          <StackPanel Grid.Column="1">
            <DockPanel>
              <StackPanel x:Name="Seat" DockPanel.Dock="Right" Orientation="Horizontal" VerticalAlignment="Center" Margin="8,0,0,0" Visibility="Collapsed">
                <Ellipse x:Name="Dot" Width="9" Height="9" StrokeThickness="1.2" Margin="0,1,5,0"/><TextBlock x:Name="Word" FontSize="11.5" Foreground="Black"/></StackPanel>
              <TextBlock x:Name="Head" FontSize="14" FontWeight="Bold" Foreground="Black" TextTrimming="CharacterEllipsis"/>
            </DockPanel>
            <TextBlock x:Name="Text" FontSize="13" Foreground="Black" TextWrapping="Wrap" TextTrimming="CharacterEllipsis" LineHeight="18" LineStackingStrategy="BlockLineHeight" MaxHeight="36" Margin="0,2,0,0"/>
          </StackPanel>
        </Grid>
      </Grid>
    </Border>
  </Border>
</Window>
'@

$open = New-Object System.Collections.ArrayList   # The cards that stand there, the oldest first.
$held = New-Object System.Collections.ArrayList   # What came while Windows wanted quiet.
$out = New-Object System.IO.StreamWriter([Console]::OpenStandardOutput()); $out.AutoFlush = $true
$in = New-Object System.IO.StreamReader([Console]::OpenStandardInput())

function Set-Places {
  $area = [System.Windows.SystemParameters]::WorkArea; $y = $area.Bottom + 6
  for ($i = $open.Count - 1; $i -ge 0; $i--) {
    $w = $open[$i]; $y -= $w.ActualHeight - 24
    $w.Left = $area.Right - $w.Width + 4
    $move = New-Object System.Windows.Media.Animation.DoubleAnimation(($y - 24), [System.Windows.Duration][TimeSpan]::FromMilliseconds(220))
    $move.EasingFunction = New-Object System.Windows.Media.Animation.CubicEase
    if ([double]::IsNaN($w.Top) -or $w.Tag.fresh) { $w.Top = $y - 24; $w.Tag.fresh = $false } else { $w.BeginAnimation([System.Windows.Window]::TopProperty, $move) }
  }
}

function Remove-Card($w) {
  if (-not $open.Contains($w)) { return }
  $open.Remove($w); $w.Tag.timer.Stop()
  $fade = New-Object System.Windows.Media.Animation.DoubleAnimation(0, [System.Windows.Duration][TimeSpan]::FromMilliseconds(200))
  $fade.Add_Completed({ $w.Close() }.GetNewClosure())
  $w.BeginAnimation([System.Windows.Window]::OpacityProperty, $fade)
  Set-Places
}

function Show-Card($card) {
  $w = [System.Windows.Markup.XamlReader]::Parse($xaml)
  $w.FindName('Head').Text = [string]$card.title
  $text = [string]$card.text
  $w.FindName('Text').Text = $text
  if (-not $text) { $w.FindName('Text').Visibility = 'Collapsed' }
  $sign = $signs[[string]$card.kind]; if (-not $sign) { $sign = $signs.message }
  $sign = $sign -replace '^<(\w+)', '<$1 xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"'
  $w.FindName('Sign').Child = [System.Windows.Markup.XamlReader]::Parse($sign)
  if ($card.state) {
    $w.FindName('Seat').Visibility = 'Visible'; $w.FindName('Word').Text = [string]$card.state
    $brush = (New-Object System.Windows.Media.BrushConverter).ConvertFromString($(if ($dots[[string]$card.state]) { $dots[[string]$card.state] } else { '#A8A8A8' }))
    $w.FindName('Dot').Fill = $brush; $w.FindName('Dot').Stroke = $(if ($card.state -eq 'free') { [System.Windows.Media.Brushes]::Black } else { $brush })
  }
  $timer = New-Object System.Windows.Threading.DispatcherTimer
  $timer.Interval = [TimeSpan]::FromSeconds(6)
  $w.Tag = @{ timer = $timer; fresh = $true; count = [int]$card.count; card = $card }
  $w.Add_SourceInitialized({ [CrWin]::Quiet((New-Object System.Windows.Interop.WindowInteropHelper($w)).Handle) }.GetNewClosure())
  $remove = ${function:Remove-Card}
  $timer.Add_Tick({ & $remove $w }.GetNewClosure())
  $w.Add_MouseEnter({ $timer.Stop() }.GetNewClosure())
  $w.Add_MouseLeave({ $timer.Start() }.GetNewClosure())
  $w.FindName('Close').Add_MouseLeftButtonUp({ param($s, $e) $e.Handled = $true; & $remove $w }.GetNewClosure())
  $w.Add_MouseLeftButtonUp({ $out.WriteLine((ConvertTo-Json @{ open = [string]$card.place } -Compress)); & $remove $w }.GetNewClosure())
  $w.Show(); [void]$open.Add($w); Set-Places
  $come = New-Object System.Windows.Media.Animation.DoubleAnimation(0, 1, [System.Windows.Duration][TimeSpan]::FromMilliseconds(260))
  $w.BeginAnimation([System.Windows.Window]::OpacityProperty, $come)
  $timer.Start()
}

function Add-Card($card) {
  if ($open.Count -ge 3 -or ($open.Count -eq 1 -and $open[0].Tag.count -gt 1)) {
    # A fourth one: all of them become one card with their number.
    $count = [int]$card.count; foreach ($w in @($open)) { $count += $w.Tag.count; Remove-Card $w }
    Show-Card ([pscustomobject]@{ kind = 'message'; title = "$count new"; text = ''; place = ''; count = $count })
  } else { Show-Card $card }
}

function Start-Sound($card) {
  if ($card.sound -and (Test-Path -LiteralPath $card.sound)) { (New-Object System.Media.SoundPlayer([string]$card.sound)).Play() }
}

function Save-Picture($path) {
  # For the tests: the newest card as it is drawn, and nothing else of the screen.
  $w = $open[$open.Count - 1]; $w.BeginAnimation([System.Windows.Window]::OpacityProperty, $null); $w.Opacity = 1; $w.UpdateLayout()
  $map = New-Object System.Windows.Media.Imaging.RenderTargetBitmap([int]($w.ActualWidth * 2), [int]($w.ActualHeight * 2), 192, 192, [System.Windows.Media.PixelFormats]::Pbgra32)
  $map.Render($w.Content)
  $make = New-Object System.Windows.Media.Imaging.PngBitmapEncoder; $make.Frames.Add([System.Windows.Media.Imaging.BitmapFrame]::Create($map))
  $file = [System.IO.File]::Create($path); $make.Save($file); $file.Close()
}

$script:read = $in.ReadLineAsync()
$look = New-Object System.Windows.Threading.DispatcherTimer
$look.Interval = [TimeSpan]::FromMilliseconds(100)
$look.Add_Tick({
  try {
    if ($held.Count -and [CrWin]::Free()) {
      if ($held.Count -eq 1) { Add-Card $held[0] } else { Show-Card ([pscustomobject]@{ kind = 'message'; title = "$($held.Count) new"; text = ''; place = ''; count = $held.Count }) }
      $held.Clear()
    }
    while ($script:read.IsCompleted) {
      $line = $script:read.Result
      if ($null -eq $line) { [System.Windows.Threading.Dispatcher]::ExitAllFrames(); return }
      $script:read = $in.ReadLineAsync()
      $card = ConvertFrom-Json $line
      if ($card.picture) { Save-Picture $card.picture; $out.WriteLine('{"picture":true}'); continue }
      if ($card.ask) { $out.WriteLine((ConvertTo-Json @{ cards = $open.Count; titles = @($open | ForEach-Object { $_.FindName('Head').Text }); held = $held.Count; mouse = @($open | ForEach-Object { $_.IsMouseOver }); free = [CrWin]::Free() } -Compress)); continue }
      if (-not $card.count) { $card | Add-Member count 1 -Force }
      if (-not $card.show) { if ([CrWin]::Free()) { Start-Sound $card } } elseif ($card.force -or [CrWin]::Free()) { Add-Card $card; Start-Sound $card } else { [void]$held.Add($card) }
    }
  } catch { [Console]::Error.WriteLine($_.Exception.Message + ' ' + $_.InvocationInfo.PositionMessage) }
})
$look.Start()
$out.WriteLine('{"ready":true}')
[System.Windows.Threading.Dispatcher]::PushFrame((New-Object System.Windows.Threading.DispatcherFrame))
