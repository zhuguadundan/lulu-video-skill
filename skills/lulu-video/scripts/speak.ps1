# Windows PowerShell 5.1, System.Speech. Read only local text, create new WAVs.
param(
    [Parameter(Mandatory)][string]$Timeline,
    [string]$Voice,
    [switch]$Cartoon,
    [hashtable]$ExtraRoles = @{}
)
$ErrorActionPreference = 'Stop'

function Get-DialogueEndSample([byte[]]$Pcm) {
    # 48 kHz mono s16le. Only inspect the contiguous quiet tail (about -60 dBFS).
    $samples = $Pcm.Length / 2
    $end = $samples
    while ($end -gt 0 -and [Math]::Abs([int][BitConverter]::ToInt16($Pcm, 2 * ($end - 1))) -le 32) {
        $end--
    }
    if (!$end) { throw "Silent dialogue" }
    if ($samples - $end -gt 48 * 200) { return $end + 48 * 60 }
    return $samples
}

Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = $speaker.GetInstalledVoices() | Where-Object {
    $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'zh-CN'
} | ForEach-Object { $_.VoiceInfo.Name }
if (!$Voice) { $Voice = @($voices)[0] }
if (!$Voice -or $Voice -notin $voices) { throw "Install a zh-CN desktop voice. Available: $voices" }
$speaker.SelectVoice($Voice)
$dir = Split-Path -Parent (Resolve-Path -LiteralPath $Timeline).Path
$shots = Get-Content -LiteralPath $Timeline -Encoding UTF8 -Raw | ConvertFrom-Json
if ($shots.PSObject.Properties['shots']) { $shots = $shots.shots }
# Rate and pitch in semitones. Keep one setting per character across shots.
$roles = @{ '噜噜' = @(0,-3); '噜妹' = @(0,2); '嘟嘟' = @(1,1); '草地牛' = @(-1,-5) }
foreach ($name in $ExtraRoles.Keys) { $roles[$name] = $ExtraRoles[$name] }
if ($Cartoon) { $roles['噜噜'] = @(1,4) }
try {
    foreach ($shot in $shots) {
        $keys = @('shotId', 'shot', 'id' | Where-Object { $shot.PSObject.Properties[$_] })
        $id = $shot.($keys[0])
        if ($keys.Count -ne 1 -or $id -isnot [string] -or $id -cnotmatch '^S[0-9]+-[0-9]+$') {
            throw "Invalid shot id"
        }
        $i = 0
        foreach ($line in $shot.lines) {
            $i++
            $output = Join-Path $dir ('{0}-{1:D2}.wav' -f $id, $i)
            if (Test-Path -LiteralPath $output) { throw "Use a new version folder: $output" }
            if (!$roles.ContainsKey($line.role)) { throw "Add role to the voice map: $($line.role)" }
            $rate, $pitch = $roles[$line.role]
            if ([string]::IsNullOrWhiteSpace($line.text)) { throw "Missing dialogue text" }
            $speaker.Rate = $rate
            $temp = [IO.Path]::GetTempFileName()
            $pcm = [IO.Path]::GetTempFileName()
            try {
                $speaker.SetOutputToWaveFile($temp)
                $speaker.Speak([string]$line.text)
                $speaker.SetOutputToNull()
                $ratio = [Math]::Pow(2, $pitch / 12)
                $hz = [int](48000 * $ratio)
                $tempo = (1 / $ratio).ToString('F6', [Globalization.CultureInfo]::InvariantCulture)
                & ffmpeg -nostdin -v error -y -i $temp -af "aresample=48000,asetrate=$hz,aresample=48000,atempo=$tempo" -ac 1 -f s16le $pcm
                if ($LASTEXITCODE) { throw "Failed to convert $output" }
                $end = Get-DialogueEndSample ([IO.File]::ReadAllBytes($pcm))
                & ffmpeg -nostdin -v error -n -f s16le -ar 48000 -ac 1 -i $pcm -af "atrim=end_sample=$end" -c:a pcm_s16le $output
                if ($LASTEXITCODE) { throw "Failed to convert $output" }
                Write-Output "$output $Voice $rate $pitch"
            } finally {
                $speaker.SetOutputToNull()
                Remove-Item -LiteralPath $temp, $pcm
            }
        }
    }
} finally {
    $speaker.Dispose()
}
