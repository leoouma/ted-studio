@echo off
rem Rebuilds the Rust speed module (needs Rust from https://rustup.rs).
cd /d "%~dp0rust\tedfast"
cargo build --release || (pause & exit /b 1)
copy /y "target\release\tedfast.dll" "%~dp0tedstudio\native\tedfast.pyd"
echo Done. Restart TED Studio.
pause
