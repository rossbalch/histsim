import json, sys
from dataclasses import replace
from histsim.bundle import Bundle
from histsim.scenario import load
from histsim.sim.engine import Simulation
out={}
for name in ("poc","fifth"):
    sc=load(f"scenarios/{name}.toml")
    for on in (False, True):
        s2=replace(sc, hazards={"enabled":on}, disease={"enabled":on})
        sim=Simulation(s2,Bundle(sc.bundle),seed=1); sim.run(300)
        out[f"{name} parts={'on' if on else 'off'}"]=sim.digest()
print(json.dumps(out,indent=1))
json.dump(out,open(sys.argv[1],"w"),indent=1)
