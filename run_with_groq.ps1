$ErrorActionPreference = "Stop"

# Set GROQ_API_KEY in your local environment, or leave it unset for local analyst mode.
$env:GROQ_MODELS = "openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b"
if (-not $env:FIELDNOTE_PORT) { $env:FIELDNOTE_PORT = "8001" }

try {
    python (Join-Path $PSScriptRoot "serve.py")
} finally {
    Remove-Item Env:GROQ_MODELS -ErrorAction SilentlyContinue
}
