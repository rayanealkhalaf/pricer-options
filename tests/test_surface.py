"""La surface 3D recalcule les grecques en JavaScript : elle doit égaler Python."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from pricer import grecques_bsm, prix_bsm

JS = Path(__file__).resolve().parents[1] / "assets" / "surface.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js absent")
def test_javascript_egal_python():
    cas = [
        (S, 100.0, 0.05, 0.02, vol, T, option)
        for S in (60.0, 100.0, 140.0)
        for vol in (0.05, 0.2, 1.0)
        for T in (0.03, 1.0, 5.0)
        for option in ("call", "put")
    ]
    entrees = [
        dict(zip(("S", "K", "r", "q", "vol", "T"), c[:6], strict=True), call=c[6] == "call")
        for c in cas
    ]
    script = (
        "const src=require('fs').readFileSync(process.argv[1],'utf8');"
        "import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))"
        ".then(m=>console.log(JSON.stringify(JSON.parse(process.argv[2]).map(m.grandeurs))))"
    )
    sortie = subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(entrees)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    for c, js in zip(cas, json.loads(sortie.stdout), strict=True):
        assert js.pop("prix") == pytest.approx(prix_bsm(*c), abs=1e-9)
        python = grecques_bsm(*c).en_dict()
        for nom, valeur in js.items():
            assert valeur == pytest.approx(python[nom], abs=1e-9), (c, nom)
