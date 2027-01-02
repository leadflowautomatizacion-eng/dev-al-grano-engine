//! inochi-render <modelo.inp|inx> <controles.csv> <ancho> <alto> <fotogramas> <fps> <cam_x> <cam_y> <cam_escala>
//! controles.csv: fotograma,parametro,x,y   (solo hace falta escribir lo que cambia)
//! Escribe RGBA crudo (ancho*alto*4 por fotograma) en stdout.
use std::collections::HashMap;
use std::io::{BufRead, Write};

use glam::Vec2;
use glow::HasContext;
use inox2d::formats::inp::parse_inp;
use inox2d::render::InoxRendererExt;
use inox2d_opengl::OpenglRenderer;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (w, h): (i32, i32) = (a[3].parse().unwrap(), a[4].parse().unwrap());
    let frames: usize = a[5].parse().unwrap();
    let fps: f32 = a[6].parse().unwrap();
    let cam = Vec2::new(a[7].parse().unwrap(), a[8].parse().unwrap());
    let scale: f32 = a[9].parse().unwrap();

    // controles por fotograma
    let mut ctl: HashMap<usize, Vec<(String, Vec2)>> = HashMap::new();
    for line in std::io::BufReader::new(std::fs::File::open(&a[2]).unwrap()).lines() {
        let l = line.unwrap();
        let p: Vec<&str> = l.split(',').collect();
        if p.len() < 4 || p[0].starts_with('#') { continue; }
        ctl.entry(p[0].parse().unwrap()).or_default()
            .push((p[1].to_string(), Vec2::new(p[2].parse().unwrap(), p[3].parse().unwrap())));
    }

    // EGL sin ventana (Mesa)
    let lib = unsafe { libloading::Library::new("libEGL.so.1").unwrap() };
    let egl = unsafe { khronos_egl::DynamicInstance::<khronos_egl::EGL1_4>::load_required_from(lib).unwrap() };
    let disp = unsafe { egl.get_display(khronos_egl::DEFAULT_DISPLAY) }.unwrap();
    egl.initialize(disp).unwrap();
    let cfg_attr = [khronos_egl::SURFACE_TYPE, khronos_egl::PBUFFER_BIT, khronos_egl::RENDERABLE_TYPE, khronos_egl::OPENGL_BIT,
        khronos_egl::RED_SIZE, 8, khronos_egl::GREEN_SIZE, 8, khronos_egl::BLUE_SIZE, 8, khronos_egl::ALPHA_SIZE, 8,
        khronos_egl::STENCIL_SIZE, 8, khronos_egl::DEPTH_SIZE, 24, khronos_egl::NONE];
    let cfg = egl.choose_first_config(disp, &cfg_attr).unwrap().expect("sin config EGL");
    let surf = egl.create_pbuffer_surface(disp, cfg, &[khronos_egl::WIDTH, w, khronos_egl::HEIGHT, h, khronos_egl::NONE]).unwrap();
    egl.bind_api(khronos_egl::OPENGL_API).unwrap();
    let ctx = egl.create_context(disp, cfg, None, &[khronos_egl::CONTEXT_MAJOR_VERSION, 3, khronos_egl::CONTEXT_MINOR_VERSION, 3,
        khronos_egl::CONTEXT_OPENGL_PROFILE_MASK, khronos_egl::CONTEXT_OPENGL_CORE_PROFILE_BIT, khronos_egl::NONE]).unwrap();
    egl.make_current(disp, Some(surf), Some(surf), Some(ctx)).unwrap();
    let gl = unsafe { glow::Context::from_loader_function(|s| egl.get_proc_address(s).map_or(std::ptr::null(), |p| p as *const _)) };
    let gl2 = unsafe { glow::Context::from_loader_function(|s| egl.get_proc_address(s).map_or(std::ptr::null(), |p| p as *const _)) };

    let data = std::fs::read(&a[1]).unwrap();
    let mut model = parse_inp(data.as_slice()).unwrap();
    model.puppet.init_transforms();
    model.puppet.init_rendering();
    model.puppet.init_params();
    model.puppet.init_physics();

    let mut r = OpenglRenderer::new(gl, &model).unwrap();
    r.resize(w as u32, h as u32);
    r.camera.position = cam;
    r.camera.scale = Vec2::splat(scale);

    let mut cur: HashMap<String, Vec2> = HashMap::new();
    let mut buf = vec![0u8; (w * h * 4) as usize];
    let mut row = vec![0u8; (w * 4) as usize];
    let out = std::io::stdout();
    let mut out = std::io::BufWriter::with_capacity(1 << 22, out.lock());
    let dt = 1.0 / fps;
    for f in 0..frames {
        if let Some(v) = ctl.get(&f) { for (k, val) in v { cur.insert(k.clone(), *val); } }
        unsafe { gl2.clear_color(0.0, 0.0, 0.0, 0.0); }
        r.clear();
        let pup = &mut model.puppet;
        pup.begin_frame();
        for (k, v) in &cur { let _ = pup.param_ctx.as_mut().unwrap().set(k, *v); }
        pup.end_frame(if f == 0 { 0.0 } else { dt });
        r.on_begin_draw(pup);
        r.draw(pup);
        r.on_end_draw(pup);
        unsafe {
            gl2.bind_framebuffer(glow::FRAMEBUFFER, None);
            gl2.read_pixels(0, 0, w, h, glow::RGBA, glow::UNSIGNED_BYTE, glow::PixelPackData::Slice(&mut buf[..]));
        }
        // GL tiene el origen abajo: voltear
        let rs = (w * 4) as usize;
        for y in 0..(h as usize / 2) {
            let (a0, b0) = (y * rs, (h as usize - 1 - y) * rs);
            row.copy_from_slice(&buf[a0..a0 + rs]);
            buf.copy_within(b0..b0 + rs, a0);
            buf[b0..b0 + rs].copy_from_slice(&row);
        }
        out.write_all(&buf).unwrap();
    }
    out.flush().unwrap();
}
