//! TED Studio.exe: a tiny launcher. It finds the installed Python 3 (pythonw.exe),
//! starts TedStudio.pyw from the folder the exe sits in, and exits. No console window.
#![windows_subsystem = "windows"]

use std::env;
use std::path::{Path, PathBuf};
use std::process::Command;

#[cfg(windows)]
use std::os::windows::process::CommandExt;

const CREATE_NO_WINDOW: u32 = 0x0800_0000;
const DETACHED_PROCESS: u32 = 0x0000_0008;

fn app_dir() -> PathBuf {
    env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(Path::to_path_buf))
        .unwrap_or_else(|| PathBuf::from("."))
}

fn on_path(name: &str) -> Option<PathBuf> {
    let path = env::var_os("PATH")?;
    env::split_paths(&path)
        .map(|d| d.join(name))
        // skip the Microsoft Store stubs in WindowsApps: they open the Store instead of Python
        .find(|p| p.is_file() && !p.to_string_lossy().to_lowercase().contains("windowsapps"))
}

/// Newest Python 3 under the usual install folders (per-user and all-users).
fn installed_pythonw() -> Option<PathBuf> {
    let mut roots = Vec::new();
    if let Some(l) = env::var_os("LOCALAPPDATA") {
        roots.push(PathBuf::from(l).join("Programs").join("Python"));
    }
    for v in ["ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"] {
        if let Some(p) = env::var_os(v) {
            roots.push(PathBuf::from(p));
        }
    }
    roots.push(PathBuf::from("C:\\"));
    let mut best: Option<(u32, PathBuf)> = None;
    for r in roots {
        let Ok(rd) = std::fs::read_dir(&r) else { continue };
        for e in rd.flatten() {
            let name = e.file_name().to_string_lossy().to_lowercase();
            let Some(ver) = name.strip_prefix("python3") else { continue };
            let minor: u32 = ver.chars().take_while(|c| c.is_ascii_digit()).collect::<String>().parse().unwrap_or(0);
            let exe = e.path().join("pythonw.exe");
            if exe.is_file() && best.as_ref().map_or(true, |(m, _)| minor > *m) {
                best = Some((minor, exe));
            }
        }
    }
    best.map(|(_, p)| p)
}

#[cfg(windows)]
fn message(text: &str) {
    #[link(name = "user32")]
    extern "system" {
        fn MessageBoxW(hwnd: isize, text: *const u16, caption: *const u16, kind: u32) -> i32;
    }
    let w = |s: &str| s.encode_utf16().chain(Some(0)).collect::<Vec<u16>>();
    unsafe {
        MessageBoxW(0, w(text).as_ptr(), w("TED Studio").as_ptr(), 0x30);
    }
}

#[cfg(not(windows))]
fn message(text: &str) {
    eprintln!("{text}");
}

fn spawn(exe: &Path, pre: &[&str], script: &Path, dir: &Path) -> bool {
    let mut c = Command::new(exe);
    c.args(pre).arg(script).current_dir(dir);
    #[cfg(windows)]
    c.creation_flags(CREATE_NO_WINDOW | DETACHED_PROCESS);
    c.spawn().is_ok()
}

fn main() {
    let dir = app_dir();
    let script = dir.join("TedStudio.pyw");
    if !script.is_file() {
        message(&format!(
            "TedStudio.pyw was not found next to this program.\n\nKeep \"TED Studio.exe\" in the TedStudio folder:\n{}",
            dir.display()
        ));
        return;
    }
    // 1. pythonw on PATH, 2. the py launcher (pyw -3), 3. the usual install folders
    if let Some(p) = on_path("pythonw.exe") {
        if spawn(&p, &[], &script, &dir) {
            return;
        }
    }
    if let Some(p) = on_path("pyw.exe") {
        if spawn(&p, &["-3"], &script, &dir) {
            return;
        }
    }
    if let Some(p) = installed_pythonw() {
        if spawn(&p, &[], &script, &dir) {
            return;
        }
    }
    let _ = (CREATE_NO_WINDOW, DETACHED_PROCESS);
    message(
        "Python 3 was not found.\n\nInstall it from https://www.python.org/downloads/ \
         (tick \"Add python.exe to PATH\"), then start TED Studio again.",
    );
}
