# Render Still Veloz Parkir Sendiri (GitHub Actions)

Paket render still pose-to-pose, 23 shot vertikal 540x960, Blender Cycles
emission toon samples=1, palette Standard, tanpa outline, kota hidup siang.

## Cara dispatch
1. Push folder ini sebagai `veloz-parkir-sendiri/` di repo + workflow
   `.github/workflows/render-veloz-still.yml`.
2. GitHub > Actions > "Render Veloz Parkir Sendiri Still" > Run workflow.
   Push yang menyentuh `veloz-parkir-sendiri/**` juga memicu render.
3. Hasil: artifact `veloz-parkir-sendiri-still` (23 PNG + 2 contact sheet).

Aset GLB disimpan sebagai `.glb.b64` (teks) agar bisa dipush lewat API;
workflow men-decode-nya sebelum render. File di repo publik terlihat semua
orang, jangan taruh rahasia.
