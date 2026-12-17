@echo off
rem Rebuilds "TED Studio.exe" (needs Rust from https://rustup.rs).
cd /d "%~dp0rust\launcher"
cargo build --release || (pause & exit /b 1)
copy /y "target\release\tedstudio.exe" "%~dp0TED Studio.exe"
echo Done.
pause
