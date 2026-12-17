// Embeds the app icon and version info into TED Studio.exe (Windows only).
use std::{env, path::PathBuf, process::Command};

fn main() {
    println!("cargo:rerun-if-changed=app.rc");
    println!("cargo:rerun-if-changed=../../tedstudio/assets/icon.ico");
    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") {
        return;
    }
    let out = PathBuf::from(env::var("OUT_DIR").unwrap()).join("app_res.o");
    let gnu = env::var("CARGO_CFG_TARGET_ENV").as_deref() == Ok("gnu");
    if gnu {
        let windres = if cfg!(windows) { "windres" } else { "x86_64-w64-mingw32-windres" };
        let ok = Command::new(windres)
            .args(["app.rc", "-O", "coff", "-o"])
            .arg(&out)
            .status()
            .map(|s| s.success())
            .unwrap_or(false);
        if ok {
            println!("cargo:rustc-link-arg-bins={}", out.display());
        } else {
            println!("cargo:warning=windres not found: building without the icon");
        }
    } else {
        // MSVC: rc.exe from the Windows SDK
        let res = out.with_extension("res");
        let ok = Command::new("rc")
            .arg("/nologo").arg("/fo").arg(&res).arg("app.rc")
            .status()
            .map(|s| s.success())
            .unwrap_or(false);
        if ok {
            println!("cargo:rustc-link-arg-bins={}", res.display());
        } else {
            println!("cargo:warning=rc.exe not found: building without the icon");
        }
    }
}
