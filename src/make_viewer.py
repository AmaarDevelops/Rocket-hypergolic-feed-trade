from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAD_DIR = ROOT / "cad"
DIM_PATH = ROOT / "results" / "cad_dimensions.json"


def b64_stl(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def main() -> None:
    dims = json.loads(DIM_PATH.read_text())
    rr_b64 = b64_stl(CAD_DIR / "vehicle_RR_COPV.stl")
    rb_b64 = b64_stl(CAD_DIR / "vehicle_RB_COPV_n1.30.stl")
    cut_b64 = b64_stl(CAD_DIR / "stage2_cutaway.stl")

    # Exact Z-boundaries from build_vehicle.py for per-part shader coloring
    rr_s1_top = 0.77 + 0.42 + dims["RR_COPV"]["S1"]["tank_stack_len_m"] + 0.36 + 0.12
    rb_s1_top = 0.77 + 0.42 + dims["RB_COPV_n1.30"]["S1"]["tank_stack_len_m"] + 0.36 + 0.12

    rr_s2_fuel_top = 1.30 + dims["RR_COPV"]["S2"]["fuel_cyl_len_m"] + 2.0 * dims["RR_COPV"]["S2"]["dome_height_m"]
    rb_s2_fuel_top = 1.30 + dims["RB_COPV_n1.30"]["S2"]["fuel_cyl_len_m"] + 2.0 * dims["RB_COPV_n1.30"]["S2"]["dome_height_m"]

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>3D CAD Viewer — Regulated vs. Blowdown Launch Vehicle</title>
  <style>
    body {{ margin: 0; background: #0b1120; color: #f8fafc; font-family: system-ui, sans-serif; overflow: hidden; }}
    #hud {{ position: absolute; top: 14px; left: 14px; z-index: 10; background: rgba(15,23,42,0.90);
           padding: 14px 16px; border-radius: 10px; border: 1px solid #334155; max-width: 340px; }}
    h1 {{ font-size: 15px; margin: 0 0 6px; }}
    p {{ font-size: 12px; color: #cbd5e1; margin: 4px 0 10px; line-height: 1.4; }}
    button {{ background: #1e293b; color: #f8fafc; border: 1px solid #475569; padding: 6px 10px;
              border-radius: 6px; cursor: pointer; font-size: 12px; margin-right: 6px; }}
    button.active {{ background: #2563eb; border-color: #3b82f6; }}
    .legend {{ margin-top: 10px; padding-top: 8px; border-top: 1px solid #334155;
               display: grid; grid-template-columns: 1fr 1fr; gap: 5px 10px; font-size: 11px; color: #cbd5e1; }}
    .item {{ display: flex; align-items: center; gap: 6px; }}
    .swatch {{ width: 10px; height: 10px; border-radius: 2px; flex-shrink: 0; }}
    canvas {{ display: block; width: 100vw; height: 100vh; cursor: grab; }}
    canvas:active {{ cursor: grabbing; }}
  </style>
</head>
<body>
  <div id="hud">
    <h1>R/R | COPV vs. R/B | COPV (n = 1.30)</h1>
    <p>Left: Regulated (11,589 kg GLOM). Right: Blowdown (13,126 kg GLOM, +1.02 m S2 stretch). Drag to rotate, scroll to zoom.</p>
    <button id="btnFull" class="active">Full Vehicles</button>
    <button id="btnCut">Stage-2 Cutaway</button>
    <div class="legend">
      <div class="item"><span class="swatch" style="background:#f1f5f9"></span>Airframe & Fairing</div>
      <div class="item"><span class="swatch" style="background:#334155"></span>Nozzles & Rings</div>
      <div class="item"><span class="swatch" style="background:#1e293b"></span>Interstage & Raceways</div>
      <div class="item"><span class="swatch" style="background:#f59e0b"></span>COPV Helium Sphere</div>
      <div class="item"><span class="swatch" style="background:#2563eb"></span>MMH Fuel Tank</div>
      <div class="item"><span class="swatch" style="background:#dc2626"></span>N₂O₄ Oxidizer Tank</div>
    </div>
  </div>
  <canvas id="gl"></canvas>
  <script>
    const canvas = document.getElementById('gl');
    const gl = canvas.getContext('webgl');

    const vsSrc = `
      attribute vec3 aPos;
      attribute vec3 aNorm;
      uniform mat4 uProj;
      uniform mat4 uView;
      uniform vec3 uOffset;
      varying vec3 vNorm;
      varying vec3 vLocalPos;
      void main() {{
        vNorm = aNorm;
        vLocalPos = aPos;
        gl_Position = uProj * uView * vec4(aPos + uOffset, 1.0);
      }}
    `;

    const fsSrc = `
      precision mediump float;
      varying vec3 vNorm;
      varying vec3 vLocalPos;
      uniform int uMode;       // 0 = full RR, 1 = full RB, 2 = cutaway
      uniform float uS1Top;
      uniform float uFuelTopRR;
      uniform float uFuelTopRB;

      vec3 shadePart() {{
        float z = vLocalPos.z;
        float r = length(vLocalPos.xy);

        vec3 cWhite   = vec3(0.94, 0.96, 0.98);
        vec3 cNozzle  = vec3(0.22, 0.25, 0.30);
        vec3 cDark    = vec3(0.13, 0.16, 0.21);
        vec3 cRaceway = vec3(0.30, 0.35, 0.42);
        vec3 cFuel    = vec3(0.16, 0.44, 0.88);
        vec3 cOx      = vec3(0.84, 0.22, 0.20);
        vec3 cGold    = vec3(0.95, 0.62, 0.12);

        if (uMode < 2) {{
          // S1 nozzle bell below skirt
          if (z < 0.78) return cNozzle;
          // Aft clamping ring
          if (z < 0.86) return cDark;
          // S1 fuselage region
          if (z < uS1Top - 0.04) {{
            if (r > 0.626) return cRaceway; // protruding raceways
            return cWhite;
          }}
          // S1/S2 separation ring & tapered interstage
          float zIS = uS1Top + 0.85;
          if (z < zIS + 0.04) return cDark;
          // S2 fuselage + ogive fairing
          if (r > 0.476) return cRaceway;
          return cWhite;
        }} else {{
          // Stage-2 cutaway coloring
          float x = vLocalPos.x;
          float rLocal = length(vec2(x - (x < 0.0 ? -0.95 : 0.95), vLocalPos.y));
          float fuelSplit = (x < 0.0) ? uFuelTopRR : uFuelTopRB;

          if (z < 0.96) return cNozzle;
          if (z < 1.04) return cDark;
          // Internal components inside S2 skin (rLocal < 0.468)
          if (rLocal < 0.468 && z > 1.04) {{
            if (z < 1.32 && x < 0.0) return cGold; // R/R COPV helium sphere
            if (z < fuelSplit + 0.10) return cFuel;
            return cOx;
          }}
          if (rLocal > 0.476) return cRaceway;
          return cWhite;
        }}
      }}

      void main() {{
        vec3 n = normalize(vNorm);
        vec3 l1 = normalize(vec3(0.55, -0.65, 0.85));
        vec3 l2 = normalize(vec3(-0.6, 0.5, -0.3));
        float spec = pow(max(dot(reflect(-l1, n), normalize(vec3(0.0, -1.0, 0.3))), 0.0), 18.0) * 0.18;
        float diff = max(dot(n, l1), 0.0) * 0.76 + max(dot(n, l2), 0.0) * 0.26 + 0.22;
        vec3 base = shadePart();
        gl_FragColor = vec4(base * diff + vec3(spec), 1.0);
      }}
    `;

    function compile(type, src) {{
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      return s;
    }}
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl.VERTEX_SHADER, vsSrc));
    gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fsSrc));
    gl.linkProgram(prog);
    gl.useProgram(prog);

    const aPos = gl.getAttribLocation(prog, 'aPos');
    const aNorm = gl.getAttribLocation(prog, 'aNorm');
    const uProj = gl.getUniformLocation(prog, 'uProj');
    const uView = gl.getUniformLocation(prog, 'uView');
    const uOffset = gl.getUniformLocation(prog, 'uOffset');
    const uMode = gl.getUniformLocation(prog, 'uMode');
    const uS1Top = gl.getUniformLocation(prog, 'uS1Top');
    const uFuelTopRR = gl.getUniformLocation(prog, 'uFuelTopRR');
    const uFuelTopRB = gl.getUniformLocation(prog, 'uFuelTopRB');

    gl.uniform1f(uFuelTopRR, {rr_s2_fuel_top:.4f});
    gl.uniform1f(uFuelTopRB, {rb_s2_fuel_top:.4f});

    function parseSTL(b64) {{
      const raw = atob(b64);
      const buf = new ArrayBuffer(raw.length);
      const u8 = new Uint8Array(buf);
      for (let i = 0; i < raw.length; i++) u8[i] = raw.charCodeAt(i);
      const dv = new DataView(buf);
      const triCount = dv.getUint32(80, true);
      const pos = new Float32Array(triCount * 9);
      const norm = new Float32Array(triCount * 9);
      let off = 84;
      for (let t = 0; t < triCount; t++) {{
        const nx = dv.getFloat32(off, true);
        const ny = dv.getFloat32(off + 4, true);
        const nz = dv.getFloat32(off + 8, true);
        off += 12;
        for (let v = 0; v < 3; v++) {{
          const idx = t * 9 + v * 3;
          pos[idx] = dv.getFloat32(off, true);
          pos[idx + 1] = dv.getFloat32(off + 4, true);
          pos[idx + 2] = dv.getFloat32(off + 8, true);
          norm[idx] = nx; norm[idx + 1] = ny; norm[idx + 2] = nz;
          off += 12;
        }}
        off += 2;
      }}
      const pBuf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, pBuf);
      gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
      const nBuf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, nBuf);
      gl.bufferData(gl.ARRAY_BUFFER, norm, gl.STATIC_DRAW);
      return {{ pBuf, nBuf, count: triCount * 3 }};
    }}

    const meshRR = parseSTL("{rr_b64}");
    const meshRB = parseSTL("{rb_b64}");
    const meshCut = parseSTL("{cut_b64}");

    let viewMode = 'full';
    let yaw = 0.45, pitch = 0.22, dist = 19.0, targetZ = 6.5;

    document.getElementById('btnFull').onclick = () => {{
      viewMode = 'full'; dist = 19.0; targetZ = 6.5; yaw = 0.45;
      document.getElementById('btnFull').classList.add('active');
      document.getElementById('btnCut').classList.remove('active');
    }};
    document.getElementById('btnCut').onclick = () => {{
      viewMode = 'cut'; dist = 8.5; targetZ = 2.6; yaw = 0.0;
      document.getElementById('btnCut').classList.add('active');
      document.getElementById('btnFull').classList.remove('active');
    }};

    let dragging = false, lx = 0, ly = 0;
    canvas.onmousedown = e => {{ dragging = true; lx = e.clientX; ly = e.clientY; }};
    window.onmouseup = () => dragging = false;
    window.onmousemove = e => {{
      if (!dragging) return;
      yaw += (e.clientX - lx) * 0.008;
      pitch = Math.max(-1.3, Math.min(1.3, pitch + (e.clientY - ly) * 0.008));
      lx = e.clientX; ly = e.clientY;
    }};
    canvas.onwheel = e => {{
      dist = Math.max(2.5, Math.min(40.0, dist * (e.deltaY > 0 ? 1.08 : 0.92)));
    }};

    function mat4Perspective(fov, aspect, near, far) {{
      const f = 1.0 / Math.tan(fov / 2);
      const nf = 1 / (near - far);
      return new Float32Array([
        f / aspect, 0, 0, 0,
        0, f, 0, 0,
        0, 0, (far + near) * nf, -1,
        0, 0, 2 * far * near * nf, 0
      ]);
    }}

    function mat4LookAt(eye, center, up) {{
      let zx = eye[0] - center[0], zy = eye[1] - center[1], zz = eye[2] - center[2];
      let rl = 1 / Math.hypot(zx, zy, zz); zx *= rl; zy *= rl; zz *= rl;
      let xx = up[1] * zz - up[2] * zy, xy = up[2] * zx - up[0] * zz, xz = up[0] * zy - up[1] * zx;
      rl = 1 / Math.hypot(xx, xy, xz); xx *= rl; xy *= rl; xz *= rl;
      let yx = zy * xz - zz * xy, yy = zz * xx - zx * xz, yz = zx * xy - zy * xx;
      return new Float32Array([
        xx, yx, zx, 0,
        xy, yy, zy, 0,
        xz, yz, zz, 0,
        -(xx * eye[0] + xy * eye[1] + xz * eye[2]),
        -(yx * eye[0] + yy * eye[1] + yz * eye[2]),
        -(zx * eye[0] + zy * eye[1] + zz * eye[2]), 1
      ]);
    }}

    function drawMesh(m, offset, modeInt, s1Top) {{
      gl.uniform3fv(uOffset, offset);
      gl.uniform1i(uMode, modeInt);
      gl.uniform1f(uS1Top, s1Top);
      gl.bindBuffer(gl.ARRAY_BUFFER, m.pBuf);
      gl.enableVertexAttribArray(aPos);
      gl.vertexAttribPointer(aPos, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, m.nBuf);
      gl.enableVertexAttribArray(aNorm);
      gl.vertexAttribPointer(aNorm, 3, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.TRIANGLES, 0, m.count);
    }}

    function frame() {{
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clearColor(0.043, 0.067, 0.125, 1.0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);

      const ex = dist * Math.cos(pitch) * Math.sin(yaw);
      const ey = -dist * Math.cos(pitch) * Math.cos(yaw);
      const ez = targetZ + dist * Math.sin(pitch);

      gl.uniformMatrix4fv(uProj, false, mat4Perspective(0.72, canvas.width / canvas.height, 0.1, 150.0));
      gl.uniformMatrix4fv(uView, false, mat4LookAt([ex, ey, ez], [0, 0, targetZ], [0, 0, 1]));

      if (viewMode === 'full') {{
        drawMesh(meshRR, [-1.35, 0, 0], 0, {rr_s1_top:.4f});
        drawMesh(meshRB, [1.35, 0, 0], 1, {rb_s1_top:.4f});
      }} else {{
        drawMesh(meshCut, [0, 0, 0], 2, 0.0);
      }}
      requestAnimationFrame(frame);
    }}
    frame();
  </script>
</body>
</html>
"""

    out_html = CAD_DIR / "viewer.html"
    out_html.write_text(html, encoding="utf-8")
    print("Generated multi-color WebGL viewer:", out_html)


if __name__ == "__main__":
    main()
