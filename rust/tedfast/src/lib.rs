//! tedfast: native helpers for TED Studio.
//!
//! PES 2021 .ted layout (14820 bytes): bytes 48..80 hold the SHA-256 of the
//! body; the body (from byte 80) is XOR-masked with that hash rotated by 5.
//! Python keeps a pure fallback for every function here.
use pyo3::exceptions::{PyIOError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict, PyList};
use sha2::{Digest, Sha256};
use std::fs;
use std::path::{Path, PathBuf};

mod render;
mod tex;

const TED_SIZE: usize = 14820;
const X0: usize = 80;
const T: usize = 5;
const TEAM: usize = 80;
const PL: usize = 2328;
const PLEN: usize = 312;
const MAX_PLAYERS: usize = 40;

fn key_from(hash: &[u8]) -> [u8; 32] {
    // rot(k, t) = k[16+t..32] ++ k[0..16+t]
    let mut k = [0u8; 32];
    let cut = 16 + T;
    k[..32 - cut].copy_from_slice(&hash[cut..32]);
    k[32 - cut..].copy_from_slice(&hash[..cut]);
    k
}

fn xor_body(buf: &mut [u8], key: &[u8; 32]) {
    for (i, c) in buf[X0..].iter_mut().enumerate() {
        *c ^= key[i & 31];
    }
}

fn unmask_vec(data: &[u8]) -> Result<Vec<u8>, String> {
    if data.len() < X0 {
        return Err(format!("file too small ({} bytes)", data.len()));
    }
    let key = key_from(&data[48..80]);
    let mut out = data.to_vec();
    xor_body(&mut out, &key);
    out[48..80].fill(0);
    Ok(out)
}

fn mask_vec(data: &[u8]) -> Result<Vec<u8>, String> {
    if data.len() < X0 {
        return Err(format!("file too small ({} bytes)", data.len()));
    }
    let mut out = data.to_vec();
    out[48..80].fill(0);
    let hash = Sha256::digest(&out[X0..]);
    let key = key_from(&hash);
    xor_body(&mut out, &key);
    out[48..80].copy_from_slice(&hash);
    Ok(out)
}

fn read_cstr(buf: &[u8], off: usize, n: usize) -> String {
    let s = &buf[off..off + n];
    let end = s.iter().position(|&b| b == 0).unwrap_or(n);
    String::from_utf8_lossy(&s[..end]).into_owned()
}

fn u32le(buf: &[u8], off: usize) -> u32 {
    u32::from_le_bytes([buf[off], buf[off + 1], buf[off + 2], buf[off + 3]])
}

fn ted_files(dir: &Path, out: &mut Vec<PathBuf>) {
    if let Ok(rd) = fs::read_dir(dir) {
        let mut entries: Vec<_> = rd.flatten().map(|e| e.path()).collect();
        entries.sort();
        for p in entries {
            if p.is_dir() {
                ted_files(&p, out);
            } else if p
                .extension()
                .map(|e| e.eq_ignore_ascii_case("ted"))
                .unwrap_or(false)
            {
                out.push(p);
            }
        }
    }
}

/// Player IDs present in an unmasked team (same rule as the Python reader).
fn player_ids(u: &[u8]) -> Vec<u32> {
    let mut ids = Vec::new();
    for s in 0..MAX_PLAYERS {
        let o = PL + s * PLEN;
        let rec = &u[o..o + PLEN];
        let pid = u32le(rec, 0);
        if pid == 0 && rec.iter().all(|&b| b == 0) {
            continue;
        }
        ids.push(pid);
    }
    ids
}

/// Remove the mask from a .ted file's bytes.
#[pyfunction]
fn unmask<'py>(py: Python<'py>, data: &[u8]) -> PyResult<Bound<'py, PyBytes>> {
    let v = unmask_vec(data).map_err(PyValueError::new_err)?;
    Ok(PyBytes::new(py, &v))
}

/// Apply the mask (and SHA-256 header) to unmasked .ted bytes.
#[pyfunction]
fn mask<'py>(py: Python<'py>, data: &[u8]) -> PyResult<Bound<'py, PyBytes>> {
    let v = mask_vec(data).map_err(PyValueError::new_err)?;
    Ok(PyBytes::new(py, &v))
}

/// True when the stored hash matches the body (file not corrupted).
#[pyfunction]
fn verify(data: &[u8]) -> bool {
    match unmask_vec(data) {
        Ok(u) => Sha256::digest(&u[X0..]).as_slice() == &data[48..80],
        Err(_) => false,
    }
}

/// Map player id -> [paths] for every .ted file under `folder` (recursive).
#[pyfunction]
fn scan_ids<'py>(py: Python<'py>, folder: &str) -> PyResult<Bound<'py, PyDict>> {
    let mut files = Vec::new();
    ted_files(Path::new(folder), &mut files);
    let out = PyDict::new(py);
    for f in files {
        let data = match fs::read(&f) {
            Ok(d) if d.len() == TED_SIZE => d,
            _ => continue,
        };
        let u = match unmask_vec(&data) {
            Ok(u) => u,
            Err(_) => continue,
        };
        let path = f.to_string_lossy().into_owned();
        for pid in player_ids(&u) {
            match out.get_item(pid)? {
                Some(l) => l.downcast::<PyList>()?.append(&path)?,
                None => out.set_item(pid, PyList::new(py, [&path])?)?,
            }
        }
    }
    Ok(out)
}

/// Quick summary of one .ted: (team_id, team_name, short_name, player_count).
#[pyfunction]
fn team_info(path: &str) -> PyResult<(u32, String, String, usize)> {
    let data = fs::read(path).map_err(|e| PyIOError::new_err(e.to_string()))?;
    if data.len() != TED_SIZE {
        return Err(PyValueError::new_err("not a PES 2021 .ted file"));
    }
    let u = unmask_vec(&data).map_err(PyValueError::new_err)?;
    Ok((
        u32le(&u, TEAM),
        read_cstr(&u, TEAM + 104, 70),
        read_cstr(&u, TEAM + 174, 4),
        player_ids(&u).len(),
    ))
}

/// Render a kit mesh: verts = f32 [x y z nx ny nz u v]*, idx = u32*, tex = RGB.
/// Returns RGB bytes of size width*height*3.
#[pyfunction]
#[pyo3(signature = (verts, idx, tex, tw, th, yaw, pitch, dist, center, width, height, ss=2, bg=(246, 247, 249)))]
#[allow(clippy::too_many_arguments)]
fn render_kit<'py>(
    py: Python<'py>,
    verts: &[u8],
    idx: &[u8],
    tex: &[u8],
    tw: usize,
    th: usize,
    yaw: f32,
    pitch: f32,
    dist: f32,
    center: (f32, f32, f32),
    width: usize,
    height: usize,
    ss: usize,
    bg: (u8, u8, u8),
) -> PyResult<Bound<'py, PyBytes>> {
    if verts.len() < 32 || idx.len() < 12 {
        return Err(PyValueError::new_err("empty mesh"));
    }
    if tw == 0 || th == 0 || tex.len() < tw * th * 3 {
        return Err(PyValueError::new_err("texture size does not match"));
    }
    if width == 0 || height == 0 || width > 4096 || height > 4096 {
        return Err(PyValueError::new_err("bad output size"));
    }
    let vw = render::View {
        yaw,
        pitch,
        dist,
        center: [center.0, center.1, center.2],
        width,
        height,
        ss,
        bg: [bg.0, bg.1, bg.2],
    };
    let out = py.allow_threads(|| render::render(verts, idx, tex, tw, th, &vw));
    Ok(PyBytes::new(py, &out))
}

#[pyfunction]
fn img_decode<'py>(py: Python<'py>, data: &[u8]) -> PyResult<(u32, u32, Bound<'py, PyBytes>)> {
    let (w, h, px) = py.allow_threads(|| tex::decode_image(data)).map_err(PyValueError::new_err)?;
    Ok((w, h, PyBytes::new(py, &px)))
}

#[pyfunction]
fn png_encode<'py>(py: Python<'py>, w: u32, h: u32, rgba: &[u8]) -> PyResult<Bound<'py, PyBytes>> {
    let out = py.allow_threads(|| tex::encode_png(w, h, rgba)).map_err(PyValueError::new_err)?;
    Ok(PyBytes::new(py, &out))
}

#[pyfunction]
#[pyo3(signature = (fmt, w, h, rgba, fast=false))]
fn bc_encode<'py>(py: Python<'py>, fmt: &str, w: usize, h: usize, rgba: &[u8], fast: bool) -> PyResult<Bound<'py, PyBytes>> {
    let out = py.allow_threads(|| tex::bc_encode(fmt, w, h, rgba, fast)).map_err(PyValueError::new_err)?;
    Ok(PyBytes::new(py, &out))
}

#[pyfunction]
fn bc_decode<'py>(py: Python<'py>, fmt: &str, w: usize, h: usize, data: &[u8]) -> PyResult<Bound<'py, PyBytes>> {
    let out = py.allow_threads(|| tex::bc_decode(fmt, w, h, data)).map_err(PyValueError::new_err)?;
    Ok(PyBytes::new(py, &out))
}

#[pyfunction]
fn downsample<'py>(py: Python<'py>, w: usize, h: usize, rgba: &[u8]) -> PyResult<(usize, usize, Bound<'py, PyBytes>)> {
    if rgba.len() != w * h * 4 || w == 0 || h == 0 {
        return Err(PyValueError::new_err("pixel buffer has the wrong size"));
    }
    let (nw, nh, out) = py.allow_threads(|| tex::downsample(w, h, rgba));
    Ok((nw, nh, PyBytes::new(py, &out)))
}

#[pymodule]
fn tedfast(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(unmask, m)?)?;
    m.add_function(wrap_pyfunction!(mask, m)?)?;
    m.add_function(wrap_pyfunction!(verify, m)?)?;
    m.add_function(wrap_pyfunction!(scan_ids, m)?)?;
    m.add_function(wrap_pyfunction!(team_info, m)?)?;
    m.add_function(wrap_pyfunction!(render_kit, m)?)?;
    m.add_function(wrap_pyfunction!(img_decode, m)?)?;
    m.add_function(wrap_pyfunction!(png_encode, m)?)?;
    m.add_function(wrap_pyfunction!(bc_encode, m)?)?;
    m.add_function(wrap_pyfunction!(bc_decode, m)?)?;
    m.add_function(wrap_pyfunction!(downsample, m)?)?;
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}
