//! Texture helpers for the TED Studio texture converter:
//! image decoding (PNG, JPEG, BMP, TGA), PNG encoding, BC1-BC5 encode/decode
//! (texpresso, a port of libsquish), BC7 decode (bcdec_rs) and mipmap
//! downsampling. All pixel buffers are RGBA8, row-major, top row first.
use image::ImageEncoder;
use texpresso::{Algorithm, Format, Params};

fn format(name: &str) -> Result<Format, String> {
    Ok(match name {
        "bc1" | "bc1a" => Format::Bc1,
        "bc2" => Format::Bc2,
        "bc3" => Format::Bc3,
        "bc4" => Format::Bc4,
        "bc5" => Format::Bc5,
        _ => return Err(format!("unknown block format {}", name)),
    })
}

pub fn decode_image(data: &[u8]) -> Result<(u32, u32, Vec<u8>), String> {
    let img = image::load_from_memory(data).map_err(|e| e.to_string())?;
    let rgba = img.to_rgba8();
    let (w, h) = rgba.dimensions();
    Ok((w, h, rgba.into_raw()))
}

pub fn encode_png(w: u32, h: u32, rgba: &[u8]) -> Result<Vec<u8>, String> {
    if rgba.len() != (w as usize) * (h as usize) * 4 {
        return Err("pixel buffer has the wrong size".into());
    }
    let mut out = Vec::new();
    image::codecs::png::PngEncoder::new(&mut out)
        .write_image(rgba, w, h, image::ExtendedColorType::Rgba8)
        .map_err(|e| e.to_string())?;
    Ok(out)
}

pub fn bc_encode(fmt: &str, w: usize, h: usize, rgba: &[u8], fast: bool) -> Result<Vec<u8>, String> {
    let f = format(fmt)?;
    if rgba.len() != w * h * 4 {
        return Err("pixel buffer has the wrong size".into());
    }
    let mut src;
    let pixels: &[u8] = if fmt == "bc1" {
        // plain BC1 has no alpha: make every pixel opaque so no texel is punched out
        src = rgba.to_vec();
        for a in src.iter_mut().skip(3).step_by(4) {
            *a = 255;
        }
        &src
    } else {
        rgba
    };
    let params = Params {
        algorithm: if fast { Algorithm::RangeFit } else { Algorithm::ClusterFit },
        weigh_colour_by_alpha: fmt != "bc1",
        ..Params::default()
    };
    let mut out = vec![0u8; f.compressed_size(w, h)];
    f.compress(pixels, w, h, params, &mut out);
    Ok(out)
}

pub fn bc_decode(fmt: &str, w: usize, h: usize, data: &[u8]) -> Result<Vec<u8>, String> {
    let mut out = vec![0u8; w * h * 4];
    if fmt == "bc7" {
        let bw = (w + 3) / 4;
        let bh = (h + 3) / 4;
        if data.len() < bw * bh * 16 {
            return Err("BC7 data is too short".into());
        }
        let mut block = [0u8; 64];
        for by in 0..bh {
            for bx in 0..bw {
                let off = (by * bw + bx) * 16;
                bcdec_rs::bc7(&data[off..off + 16], &mut block, 16);
                for y in 0..4 {
                    let py = by * 4 + y;
                    if py >= h {
                        break;
                    }
                    for x in 0..4 {
                        let px = bx * 4 + x;
                        if px >= w {
                            break;
                        }
                        let s = y * 16 + x * 4;
                        let d = (py * w + px) * 4;
                        out[d..d + 4].copy_from_slice(&block[s..s + 4]);
                    }
                }
            }
        }
        return Ok(out);
    }
    let f = format(fmt)?;
    if data.len() < f.compressed_size(w, h) {
        return Err("block data is too short".into());
    }
    f.decompress(data, w, h, &mut out);
    if fmt == "bc4" {
        // texpresso writes the single channel to red; show it as grey
        for p in out.chunks_exact_mut(4) {
            p[1] = p[0];
            p[2] = p[0];
            p[3] = 255;
        }
    }
    Ok(out)
}

/// Halve an image with a 2x2 box filter (odd edges repeat the last pixel).
pub fn downsample(w: usize, h: usize, rgba: &[u8]) -> (usize, usize, Vec<u8>) {
    let nw = (w / 2).max(1);
    let nh = (h / 2).max(1);
    let mut out = vec![0u8; nw * nh * 4];
    for y in 0..nh {
        let y0 = (y * 2).min(h - 1);
        let y1 = (y * 2 + 1).min(h - 1);
        for x in 0..nw {
            let x0 = (x * 2).min(w - 1);
            let x1 = (x * 2 + 1).min(w - 1);
            for c in 0..4 {
                let s = rgba[(y0 * w + x0) * 4 + c] as u32
                    + rgba[(y0 * w + x1) * 4 + c] as u32
                    + rgba[(y1 * w + x0) * 4 + c] as u32
                    + rgba[(y1 * w + x1) * 4 + c] as u32;
                out[(y * nw + x) * 4 + c] = ((s + 2) / 4) as u8;
            }
        }
    }
    (nw, nh, out)
}
