To check Your Station Data live or not use this PowerShell command

```
# =====================================================
# OPENWEATHER PUBLISHER - STATION LIVE MONITOR
# =====================================================

Add-Type -AssemblyName Microsoft.VisualBasic

$StationId = [Microsoft.VisualBasic.Interaction]::InputBox(
    "Enter your OpenWeather Station ID",
    "OpenWeather Station Monitor",
    "6b145778adde3b000134542a"
)

$ApiKey = [Microsoft.VisualBasic.Interaction]::InputBox(
    "Enter your OpenWeather API Key",
    "OpenWeather Authentication",
    ""
)

if ([string]::IsNullOrWhiteSpace($StationId)) {
    Write-Host "Station ID cannot be empty!" -ForegroundColor Red
    exit
}

if ([string]::IsNullOrWhiteSpace($ApiKey)) {
    Write-Host "API Key cannot be empty!" -ForegroundColor Red
    exit
}

$StationId = $StationId.Trim()
$ApiKey = $ApiKey.Trim()

$RefreshSeconds = 60

while ($true) {

    Clear-Host

    Write-Host "==================================================" -ForegroundColor Cyan
    Write-Host "          OPENWEATHER STATION LIVE MONITOR        " -ForegroundColor Cyan
    Write-Host "==================================================" -ForegroundColor Cyan

    Write-Host "Station ID : $StationId"
    Write-Host "Checked    : $(Get-Date -Format 'dd-MM-yyyy HH:mm:ss')"
    Write-Host "--------------------------------------------------"

    $Station = $null
    $Records = @()
    $ListOK = $false
    $StationOK = $false
    $MeasureOK = $false

    # STEP 1 - API AUTHENTICATION

    Write-Host "`n[STEP 1] API KEY AUTHENTICATION" -ForegroundColor Yellow

    try {
        $Url = "https://api.openweathermap.org/data/3.0/stations?appid=$ApiKey"

        $StationResponse = Invoke-RestMethod -Uri $Url -Method GET -ErrorAction Stop

        $ListOK = $true
        $StationList = @($StationResponse.value)

        Write-Host "[PASS] API KEY AUTHENTICATED" -ForegroundColor Green
        Write-Host "Stations accessible: $($StationList.Count)"

        $Station = $StationList |
            Where-Object { [string]$_.id -eq $StationId } |
            Select-Object -First 1

        if ($Station) {
            $StationOK = $true
            Write-Host "[PASS] STATION FOUND" -ForegroundColor Green
            $Station | Format-List *
        }
        else {
            Write-Host "[WARNING] STATION NOT FOUND IN ACCOUNT" -ForegroundColor Yellow
            $StationList | Format-List *
        }
    }
    catch {
        Write-Host "[FAIL] API AUTHENTICATION FAILED" -ForegroundColor Red
        Write-Host $_.Exception.Message
    }

    # STEP 2 - DIRECT STATION DETAILS

    Write-Host "`n[STEP 2] STATION DETAILS" -ForegroundColor Yellow

    try {
        $Url = "https://api.openweathermap.org/data/3.0/stations/$StationId`?appid=$ApiKey"

        $StationDetails = Invoke-RestMethod -Uri $Url -Method GET -ErrorAction Stop

        $StationOK = $true
        Write-Host "[PASS] STATION DETAILS RECEIVED" -ForegroundColor Green
        $StationDetails | ConvertTo-Json -Depth 20
    }
    catch {
        Write-Host "[FAIL] STATION DETAILS REQUEST" -ForegroundColor Red
        Write-Host $_.Exception.Message
    }

    # STEP 3 - LAST 24 HOURS MEASUREMENTS

    Write-Host "`n[STEP 3] MEASUREMENTS API" -ForegroundColor Yellow

    try {
        $To = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
        $From = $To - 86400

        $Url = "https://api.openweathermap.org/data/3.0/measurements?station_id=$StationId&type=m&limit=100&from=$From&to=$To&appid=$ApiKey"

        $Response = Invoke-RestMethod -Uri $Url -Method GET -ErrorAction Stop

        $MeasureOK = $true

        if ($null -ne $Response.value) {
            $Records = @($Response.value)
        }
        else {
            $Records = @($Response)
        }

        Write-Host "[PASS] MEASUREMENTS API ACCESSIBLE" -ForegroundColor Green
        Write-Host "Records returned: $($Records.Count)"

        if ($Records.Count -gt 0) {
            $Records |
                Sort-Object { [long]$_.dt } -Descending |
                Select-Object -First 10 |
                ForEach-Object {
                    $Timestamp = [DateTimeOffset]::FromUnixTimeSeconds(
                        [long]$_.dt
                    ).ToLocalTime()

                    Write-Host "`nTimestamp  : $($Timestamp.ToString('dd-MM-yyyy HH:mm:ss'))"
                    Write-Host "Temperature: $($_.temperature) °C"
                    Write-Host "Humidity   : $($_.humidity) %"
                    Write-Host "Pressure   : $($_.pressure) hPa"
                    Write-Host "Wind Speed : $($_.wind_speed) m/s"
                    Write-Host "Wind Gust  : $($_.wind_gust) m/s"
                    Write-Host "Wind Dir   : $($_.wind_deg)"
                }
        }
        else {
            Write-Host "[WARNING] NO MEASUREMENTS FOUND" -ForegroundColor Yellow
        }

        Write-Host "`nRAW MEASUREMENT RESPONSE:" -ForegroundColor Cyan
        $Response | ConvertTo-Json -Depth 25
    }
    catch {
        Write-Host "[FAIL] MEASUREMENTS REQUEST FAILED" -ForegroundColor Red
        Write-Host $_.Exception.Message
    }

    # STEP 4 - SUMMARY

    Write-Host "`n==================================================" -ForegroundColor Cyan
    Write-Host "                 MONITOR SUMMARY                  " -ForegroundColor Cyan
    Write-Host "==================================================" -ForegroundColor Cyan

    Write-Host "Station ID        : $StationId"
    Write-Host "API Authentication: $ListOK"
    Write-Host "Station Found     : $StationOK"
    Write-Host "Measurements API  : $MeasureOK"
    Write-Host "Records Found     : $($Records.Count)"

    Write-Host "`nNext check in $RefreshSeconds seconds..."
    Write-Host "Press CTRL + C to stop."
    Write-Host "==================================================" -ForegroundColor Cyan

    Start-Sleep -Seconds $RefreshSeconds
}
```
