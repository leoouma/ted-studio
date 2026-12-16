//! Small software renderer for the kit preview: textured, lit, z-buffered
//! triangles drawn into an RGB buffer that Tk shows as a PPM image.
//!
//! Vertices come packed as f32 little-endian [x y z nx ny nz u v] and
//! indices as u32 little-endian. The texture is RGB, row-major, with UV (0,0)
//! at the top-left (glTF convention, no flip).

fn f32_at(b: &[u8], i: usize) -> f32 {
    f32::from_le_bytes([b[i * 4], b[i * 4 + 1], b[i * 4 + 2], b[i * 4 + 3]])
}

fn u32_at(b: &[u8], i: usize) -> usize {
    u32::from_le_bytes([b[i * 4], b[i * 4 + 1], b[i * 4 + 2], b[i * 4 + 3]]) as usize
}

pub struct View {
    pub yaw: f32,
    pub pitch: f32,
    pub dist: f32,
    pub center: [f32; 3],
    pub width: usize,
    pub height: usize,
    pub ss: usize,
    pub bg: [u8; 3],
}

struct Pv {
    sx: f32,
    sy: f32,
    iz: f32, // 1 / view depth
    u: f32,
    v: f32,
    l: f32, // light factor
}

pub fn render(verts: &[u8], idx: &[u8], tex: &[u8], tw: usize, th: usize, vw: &View) -> Vec<u8> {
    let ss = vw.ss.clamp(1, 3);
    let w = vw.width * ss;
    let h = vw.height * ss;
    let nv = verts.len() / 32;
    let (sy, cy) = vw.yaw.sin_cos();
    let (sp, cp) = vw.pitch.sin_cos();
    let focal = h as f32 * 1.9;
    // light directions in view space (normalised)
    let l1 = norm([-0.45, 0.55, 0.70]);
    let l2 = norm([0.6, 0.2, 0.5]);

    let mut pv: Vec<Pv> = Vec::with_capacity(nv);
    for i in 0..nv {
        let b = i * 8;
        let x = f32_at(verts, b) - vw.center[0];
        let y = f32_at(verts, b + 1) - vw.center[1];
        let z = f32_at(verts, b + 2) - vw.center[2];
        // yaw around Y, then pitch around X
        let x1 = x * cy + z * sy;
        let z1 = -x * sy + z * cy;
        let y2 = y * cp - z1 * sp;
        let z2 = y * sp + z1 * cp;
        let depth = vw.dist - z2; // camera looks down -z from +dist
        let d = depth.max(0.01);
        let nx = f32_at(verts, b + 3);
        let ny = f32_at(verts, b + 4);
        let nz = f32_at(verts, b + 5);
        let nx1 = nx * cy + nz * sy;
        let nz1 = -nx * sy + nz * cy;
        let ny2 = ny * cp - nz1 * sp;
        let nz2 = ny * sp + nz1 * cp;
        let n = [nx1, ny2, nz2];
        // two-sided: light whichever face points at the camera
        let facing = if nz2 < 0.0 { -1.0 } else { 1.0 };
        let d1 = (dot(n, l1) * facing).max(0.0);
        let d2 = (dot(n, l2) * facing).max(0.0);
        let l = (0.38 + 0.62 * d1 + 0.22 * d2).min(1.25);
        pv.push(Pv {
            sx: w as f32 * 0.5 + x1 * focal / d,
            sy: h as f32 * 0.5 - y2 * focal / d,
            iz: 1.0 / d,
            u: f32_at(verts, b + 6),
            v: f32_at(verts, b + 7),
            l,
        });
    }

    let mut col = vec![0u8; w * h * 3];
    for p in 0..w * h {
        // soft vertical gradient background
        let yy = (p / w) as f32 / h as f32;
        let k = 1.0 - 0.10 * yy;
        col[p * 3] = (vw.bg[0] as f32 * k) as u8;
        col[p * 3 + 1] = (vw.bg[1] as f32 * k) as u8;
        col[p * 3 + 2] = (vw.bg[2] as f32 * k) as u8;
    }
    let mut zb = vec![0f32; w * h]; // stores 1/depth, larger = nearer

    let nt = idx.len() / 12;
    for t in 0..nt {
        let a = &pv[u32_at(idx, t * 3).min(nv - 1)];
        let b = &pv[u32_at(idx, t * 3 + 1).min(nv - 1)];
        let c = &pv[u32_at(idx, t * 3 + 2).min(nv - 1)];
        let area = (b.sx - a.sx) * (c.sy - a.sy) - (b.sy - a.sy) * (c.sx - a.sx);
        if area.abs() < 1e-6 {
            continue;
        }
        let minx = a.sx.min(b.sx).min(c.sx).floor().max(0.0) as i32;
        let maxx = a.sx.max(b.sx).max(c.sx).ceil().min(w as f32 - 1.0) as i32;
        let miny = a.sy.min(b.sy).min(c.sy).floor().max(0.0) as i32;
        let maxy = a.sy.max(b.sy).max(c.sy).ceil().min(h as f32 - 1.0) as i32;
        if minx > maxx || miny > maxy {
            continue;
        }
        let inv = 1.0 / area;
        for py in miny..=maxy {
            let fy = py as f32 + 0.5;
            for px in minx..=maxx {
                let fx = px as f32 + 0.5;
                let w0 = ((b.sx - fx) * (c.sy - fy) - (b.sy - fy) * (c.sx - fx)) * inv;
                let w1 = ((c.sx - fx) * (a.sy - fy) - (c.sy - fy) * (a.sx - fx)) * inv;
                let w2 = 1.0 - w0 - w1;
                if w0 < -1e-4 || w1 < -1e-4 || w2 < -1e-4 {
                    continue;
                }
                let iz = w0 * a.iz + w1 * b.iz + w2 * c.iz;
                let o = py as usize * w + px as usize;
                if iz <= zb[o] {
                    continue;
                }
                zb[o] = iz;
                let u = (w0 * a.u * a.iz + w1 * b.u * b.iz + w2 * c.u * c.iz) / iz;
                let v = (w0 * a.v * a.iz + w1 * b.v * b.iz + w2 * c.v * c.iz) / iz;
                let l = w0 * a.l + w1 * b.l + w2 * c.l;
                let tx = ((u.rem_euclid(1.0)) * tw as f32) as usize;
                let ty = ((v.rem_euclid(1.0)) * th as f32) as usize;
                let ti = (ty.min(th - 1) * tw + tx.min(tw - 1)) * 3;
                col[o * 3] = (tex[ti] as f32 * l).min(255.0) as u8;
                col[o * 3 + 1] = (tex[ti + 1] as f32 * l).min(255.0) as u8;
                col[o * 3 + 2] = (tex[ti + 2] as f32 * l).min(255.0) as u8;
            }
        }
    }

    if ss == 1 {
        return col;
    }
    // box-filter down to the requested size (anti-aliasing)
    let (ow, oh) = (vw.width, vw.height);
    let mut out = vec![0u8; ow * oh * 3];
    let n = (ss * ss) as u32;
    for y in 0..oh {
        for x in 0..ow {
            let mut s = [0u32; 3];
            for dy in 0..ss {
                for dx in 0..ss {
                    let i = ((y * ss + dy) * w + x * ss + dx) * 3;
                    s[0] += col[i] as u32;
                    s[1] += col[i + 1] as u32;
                    s[2] += col[i + 2] as u32;
                }
            }
            let o = (y * ow + x) * 3;
            out[o] = (s[0] / n) as u8;
            out[o + 1] = (s[1] / n) as u8;
            out[o + 2] = (s[2] / n) as u8;
        }
    }
    out
}

fn dot(a: [f32; 3], b: [f32; 3]) -> f32 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn norm(a: [f32; 3]) -> [f32; 3] {
    let l = dot(a, a).sqrt();
    [a[0] / l, a[1] / l, a[2] / l]
}
