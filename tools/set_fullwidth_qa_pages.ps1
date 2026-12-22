$ErrorActionPreference = 'Stop'

# Enforces full-width layout on the QA customer-issue analysis pages (published and draft).
# Credentials come from the user environment variables ATLASSIAN_EMAIL and ATLASSIAN_API_TOKEN (same as the other tools here).
# Never prints the token. Pages already set to full-width are left alone. Exit code is non-zero on failure.

$site  = 'https://caisoftware.atlassian.net'
$email = [Environment]::GetEnvironmentVariable('ATLASSIAN_EMAIL', 'User')
$token = [Environment]::GetEnvironmentVariable('ATLASSIAN_API_TOKEN', 'User')
if (-not $email -or -not $token) {
    throw 'ATLASSIAN_EMAIL and ATLASSIAN_API_TOKEN are not set as user environment variables.'
}

$pair    = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("$email`:$token"))
$headers = @{
    Authorization  = "Basic $pair"
    Accept         = 'application/json'
    'Content-Type' = 'application/json'
}

$pages = @(
    @{ id = '3194748929'; name = 'QA Customer Issue Analysis - MONARCH - Nov 2026' }
    @{ id = '3201171483'; name = 'QA Customer Issue Analysis - MONARCH - YTD 2026' }
    @{ id = '3201040411'; name = 'QA Customer Issue Analysis - IQUOTE - YTD 2026' }
)
$keys = @('content-appearance-published', 'content-appearance-draft')

$changed = 0
foreach ($page in $pages) {
    foreach ($key in $keys) {
        $url = "$site/wiki/rest/api/content/$($page.id)/property/$key"
        try {
            $prop = Invoke-RestMethod -Method Get -Uri $url -Headers $headers
            if ($prop.value -eq 'full-width') {
                "$($page.name) | $key | already full-width"
                continue
            }
            $body = @{
                key     = $key
                value   = 'full-width'
                version = @{ number = ($prop.version.number + 1) }
            } | ConvertTo-Json -Depth 5
            Invoke-RestMethod -Method Put -Uri $url -Headers $headers -Body $body | Out-Null
            "$($page.name) | $key | reset to full-width"
            $changed++
        }
        catch {
            $status = $null
            if ($_.Exception.Response) { $status = [int]$_.Exception.Response.StatusCode }
            if ($status -eq 404) {
                $body = @{ key = $key; value = 'full-width' } | ConvertTo-Json
                Invoke-RestMethod -Method Post -Uri "$site/wiki/rest/api/content/$($page.id)/property" -Headers $headers -Body $body | Out-Null
                "$($page.name) | $key | created as full-width"
                $changed++
            }
            else {
                throw
            }
        }
    }
}

# Verify every page and key
$bad = 0
foreach ($page in $pages) {
    foreach ($key in $keys) {
        $url = "$site/wiki/rest/api/content/$($page.id)/property/$key"
        $prop = Invoke-RestMethod -Method Get -Uri $url -Headers $headers
        "VERIFY $($page.name) | $key = $($prop.value)"
        if ($prop.value -ne 'full-width') { $bad++ }
    }
}

"Summary: $changed change(s) made, $bad property value(s) not full-width"
if ($bad -gt 0) { exit 1 }
