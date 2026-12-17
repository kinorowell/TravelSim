"""Build the portable archive from an already tested exe."""
import importlib.metadata as metadata
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import sys, hashlib

notices = []
def add(name, path):
    notices.append(name+"\n"+path.read_text("utf-8",errors="replace"))

add("CPython", Path(sys.base_prefix)/"LICENSE.txt")
for name in ["vue","leaflet","lucide-vue-next","@vue/runtime-core","@vue/runtime-dom","@vue/reactivity","@vue/shared"]:
    for f in (Path("node_modules")/name).glob("LICENSE*"):
        add(name,f)
for dist in metadata.distributions():
    if dist.name.lower()=="pip": continue
    for f in dist.files or ():
        if ".dist-info/" in str(f) and f.name.upper().startswith(("LICENSE","COPYING","NOTICE")):
            add(dist.name+" "+dist.version,dist.locate_file(f))

Path("dist/NOTICES.txt").write_text("\n\n".join(notices),encoding="utf-8")
bundle=Path("dist/TravelSim-Windows-x64.zip")
with ZipFile(bundle,"w",ZIP_DEFLATED) as out:
    for filename in ["dist/TravelSim.exe","dist/NOTICES.txt","README.md","INTEGRATION.md",
                     "THIRD_PARTY.md","ACCEPTANCE.md","config.example.json","examples/chengdu.json",
                     "examples/client.py","public/receiver.html","public/sdk.js","public/travel-agent.js","requirements.txt"]:
        out.write(filename,filename.removeprefix("dist/"))
with ZipFile(bundle) as archive:
    assert archive.testzip() is None
    print(archive.namelist())
print(hashlib.sha256(bundle.read_bytes()).hexdigest())

