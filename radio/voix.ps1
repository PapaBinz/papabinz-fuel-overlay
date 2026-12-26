# PapaBinZ Radio - voix de Windows (SAPI) et lecture des phrases enregistrees. Aucun acces a iRacing ni a Internet.
# Le programme Python envoie une commande par ligne ; ce script parle et repond.
$ErrorActionPreference = 'Stop'
function B64([string]$t) { [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($t)) }
function TXT([string]$b) { [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b)) }
function Sortir([string]$l) { [Console]::Out.WriteLine($l); [Console]::Out.Flush() }
try {
    $v = New-Object -ComObject SAPI.SpVoice
} catch { Sortir ('ERREUR|' + (B64 $_.Exception.Message)); exit 1 }
$vol = 100
$flux = $null
function Jouer([string]$chemin, [int]$mode) {
    $s = New-Object -ComObject SAPI.SpFileStream
    $s.Open($chemin, 0, $false)
    $v.Volume = 100                      # le volume est deja applique au fichier
    [void]$v.SpeakStream($s, $mode)
    $script:flux = $s                    # garde le fichier ouvert pendant la lecture
}
function Nommer([string]$langue, [string]$nom, [string]$chemin) {
    # Le nom du pilote, dit une seule fois dans un fichier (24 kHz, 16 bits, mono). La voix en cours ne change pas.
    $bonnes = @(); $autres = @()
    foreach ($t in $voix) {
        $l = ''; $g = ''
        try { $l = ($t.GetAttribute('Language') -split ';')[0] } catch { }
        try { $g = $t.GetAttribute('Gender') } catch { }
        $m = 0
        try { $m = [Convert]::ToInt32($l, 16) -band 0x3FF } catch { }
        if (($langue -eq 'fr' -and $m -eq 0x0C) -or ($langue -eq 'en' -and $m -eq 0x09)) {
            if ($g -eq 'Male') { $bonnes = @($t) + $bonnes } else { $bonnes += $t }
        } else { $autres += $t }
    }
    foreach ($t in ($bonnes + $autres)) {
        $f = $null
        try {
            $n = New-Object -ComObject SAPI.SpVoice
            $n.Voice = $t
            $f = New-Object -ComObject SAPI.SpFileStream
            $f.Format.Type = 26
            $f.Open($chemin, 3, $false)
            $n.AudioOutputStream = $f
            [void]$n.Speak($nom, 16)
            $f.Close()
            return $true
        } catch { if ($null -ne $f) { try { $f.Close() } catch { } } }
    }
    return $false
}
$voix = @()
try { foreach ($t in $v.GetVoices()) { $voix += $t } } catch { }
try {
    $cat = New-Object -ComObject SAPI.SpObjectTokenCategory
    $cat.SetId('HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices', $false)
    foreach ($t in $cat.EnumerateTokens()) { $voix += $t }
} catch { }
for ($i = 0; $i -lt $voix.Count; $i++) {
    $lang = ''
    try { $lang = $voix[$i].GetAttribute('Language') } catch { }
    Sortir ('VOIX|' + $i + '|' + $lang + '|' + (B64 $voix[$i].GetDescription()))
}
$sorties = @()
try { foreach ($t in $v.GetAudioOutputs()) { $sorties += $t } } catch { }
for ($i = 0; $i -lt $sorties.Count; $i++) { Sortir ('SORTIE|' + $i + '|' + (B64 $sorties[$i].GetDescription())) }
Sortir 'PRET'
while ($true) {
    $l = [Console]::In.ReadLine()
    if ($null -eq $l) { break }
    $c, $a = $l.Split('|', 2)
    try {
        switch ($c) {
            'CHOIX'   { $v.Voice = $voix[[int]$a]; Sortir ('CHOISI|' + $a) }
            'SON'     { $v.AudioOutput = $sorties[[int]$a] }
            'VOLUME'  { $vol = [int]$a }
            'VITESSE' { $v.Rate = [int]$a }
            'JOUER'   { Jouer (TXT $a) 1 }
            'JOUERU'  { Jouer (TXT $a) 3 }
            'DIRE'    { $v.Volume = $vol; [void]$v.Speak((TXT $a), 17) }
            'URGENT'  { $v.Volume = $vol; [void]$v.Speak((TXT $a), 19) }
            'NOM'     { $x = $a.Split('|'); $ok = Nommer $x[0] (TXT $x[1]) (TXT $x[2]); Sortir ('NOM|' + $x[0] + '|' + $x[1] + '|' + $x[2] + '|' + [int][bool]$ok) }
            'COUPER'  { [void]$v.Speak('', 3) }
            'ETAT'    { if ($v.WaitUntilDone(0)) { Sortir 'ETAT|0' } else { Sortir 'ETAT|1' } }
            'FIN'     { exit 0 }
        }
    } catch { Sortir ('RATE|' + $c + '|' + (B64 $_.Exception.Message)) }
}
