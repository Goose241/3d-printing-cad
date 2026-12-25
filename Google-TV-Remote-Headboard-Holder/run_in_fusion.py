import urllib.request
import json

script_path = r"C:\Users\me\OneDrive\Documents\AntiGravity\Google-Remote-Holder\generate_remote_holder.py"
stl_out = r"C:/Users/me/OneDrive/Documents/AntiGravity/Google-Remote-Holder/Google_TV_Remote_Headboard_Holder.stl"

with open(script_path, encoding="utf-8") as f:
    code = f.read()

f3d_out = r"C:/Users/me/OneDrive/Documents/AntiGravity/Google-Remote-Holder/Google_TV_Remote_Headboard_Holder.f3d"
img_out = r"C:/Users/me/OneDrive/Documents/AntiGravity/Google-Remote-Holder/preview_iso.png"
img_top = r"C:/Users/me/OneDrive/Documents/AntiGravity/Google-Remote-Holder/preview_pocket.png"

code += f"""
res_info = build_remote_holder(app, ui, export_stl_path="{stl_out}")
vp = app.activeViewport
cam = vp.camera
cam.viewOrientation = adsk.core.ViewOrientations.IsoTopRightViewOrientation
cam.isFitView = True
vp.camera = cam
vp.refresh()
vp.saveAsImageFile("{img_out}", 1200, 900)

cam2 = vp.camera
cam2.eye = adsk.core.Point3D.create(6.0, 10.0, 12.0)
cam2.target = adsk.core.Point3D.create(0.0, -3.5, 2.3)
cam2.upVector = adsk.core.Vector3D.create(0.0, 1.0, 0.0)
cam2.isFitView = True
vp.camera = cam2
vp.refresh()
vp.saveAsImageFile("{img_top}", 1200, 900)

arch_opts = design.exportManager.createFusionArchiveExportOptions("{f3d_out}")
design.exportManager.execute(arch_opts)
res_info["features"] = [f.name for f in rootComp.features]
res_info["f3d"] = "{f3d_out}"
res_info["image"] = "{img_out}"
result = res_info
"""

req = urllib.request.Request(
    "http://127.0.0.1:27183/exec",
    data=json.dumps({"code": code, "timeout": 60}).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(req, timeout=65) as resp:
    print(resp.read().decode("utf-8"))
