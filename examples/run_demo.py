import json
import numpy as np
from sno_sri.sri_load import analyze_sri_load
from sno_sri.adaptive_blindness import graph_energy, edge_upgrade

C = [[0, .25, 0], [.4, 0, .2], [0, .3, 0]]
print("DIRECTED SRIload")
print(json.dumps(analyze_sri_load(C, [.2, .5, .3], [.1, .2, .1], alpha=.7), indent=2))

W = np.array([[0,1,0,0],[1,0,1,0],[0,1,0,1],[0,0,1,0]], dtype=float)
print("\nSYMMETRIC ADAPTIVE BLINDNESS")
print(json.dumps(graph_energy(W, visible_nodes=[0,1,2]), indent=2))
print("\nEDGE UPGRADE")
print(json.dumps(edge_upgrade(W, 0, 1, .5, visible_nodes=[0,1,2]), indent=2))
