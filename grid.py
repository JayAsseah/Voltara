import networkx as nx
import numpy as np

SUBSTATION_CAPACITY   = 20.0
SUBSTATION_VOLTAGE    = 13800
WIRE_RESISTANCE_PER_PX= 0.01
POLE_BOOST            = 0.5   # poles cut resistance by 50%
DEFAULT_HOUSE_WATTS   = 500   # W
DEFAULT_WIRE_LENGTH   = 180   # px max without pole
HOUSE_LOAD_MW         = DEFAULT_HOUSE_WATTS / 1_000_000
POLE_LOAD_MW          = 100   / 1_000_000


class PowerGrid:
    def __init__(self):
        self.graph        = nx.Graph()
        self.positions    = {}
        self.node_types   = {}
        self.node_status  = {}
        self.edge_status  = {}
        self.node_watts   = {}   # per-house custom wattage
        self.node_counter = 1
        self._history     = []
        self.max_wire_len = DEFAULT_WIRE_LENGTH
        self._add_substation()

    def _add_substation(self):
        nid = 'substation'
        self.graph.add_node(nid, capacity=SUBSTATION_CAPACITY,
                            voltage=SUBSTATION_VOLTAGE, load=0.0, node_type='substation')
        self.positions[nid]   = (390, 260)
        self.node_types[nid]  = 'substation'
        self.node_status[nid] = 'powered'
        self.node_watts[nid]  = 0

    def add_node(self, x, y, node_type, watts=None):
        x = max(30, min(750, int(x)))
        y = max(30, min(490, int(y)))
        for nid, (nx_, ny_) in self.positions.items():
            if abs(nx_ - x) < 22 and abs(ny_ - y) < 22:
                return None, "Too close to another node."
        nid  = f"{node_type}_{self.node_counter}"
        self.node_counter += 1
        w    = watts if watts else (DEFAULT_HOUSE_WATTS if node_type == 'house' else 100)
        load = w / 1_000_000
        self.graph.add_node(nid, load=load, node_type=node_type)
        self.positions[nid]   = (x, y)
        self.node_types[nid]  = node_type
        self.node_status[nid] = 'offline'
        self.node_watts[nid]  = w
        self._history.append(('add_node', nid))
        self._update_power_status()
        return nid, "OK"

    def set_house_watts(self, nid, watts):
        if nid not in self.graph or self.node_types.get(nid) != 'house':
            return False, "Node not found or not a house."
        self.node_watts[nid] = watts
        self.graph.nodes[nid]['load'] = watts / 1_000_000
        self._update_power_status()
        return True, f"{nid} set to {watts}W"

    def set_max_wire_length(self, length):
        self.max_wire_len = int(length)

    def add_wire(self, node_a, node_b):
        if node_a == node_b:
            return False, "Cannot connect a node to itself."
        if node_a not in self.graph or node_b not in self.graph:
            return False, "Node not found."
        if self.graph.has_edge(node_a, node_b):
            return False, "Wire already exists."
        dist = self._dist(node_a, node_b)
        one_is_pole = (self.node_types.get(node_a) == 'pole' or
                       self.node_types.get(node_b) == 'pole')
        is_sub_edge = 'substation' in (node_a, node_b)
        limit = self.max_wire_len * (1.8 if is_sub_edge else (1.3 if one_is_pole else 1.0))
        if dist > limit:
            return False, f"Wire too long ({dist:.0f}px, max {limit:.0f}px). Add a pole."
        resistance = dist * WIRE_RESISTANCE_PER_PX
        if one_is_pole:
            resistance *= POLE_BOOST
        self.graph.add_edge(node_a, node_b, resistance=resistance, length=dist)
        self.edge_status[(node_a, node_b)] = 'active'
        self._history.append(('add_wire', (node_a, node_b)))
        self._update_power_status()
        return True, "Wire connected."

    def remove_node(self, nid):
        if nid == 'substation':
            return False, "Cannot remove substation."
        if nid not in self.graph:
            return False, "Node not found."
        saved = list(self.graph.edges(nid, data=True))
        self._history.append(('remove_node', (nid, self.positions[nid],
                               self.node_types[nid], self.node_watts.get(nid, 500), saved)))
        for e in list(self.graph.edges(nid)):
            self.edge_status.pop((e[0],e[1]),None)
            self.edge_status.pop((e[1],e[0]),None)
        self.graph.remove_node(nid)
        self.positions.pop(nid, None)
        self.node_types.pop(nid, None)
        self.node_status.pop(nid, None)
        self.node_watts.pop(nid, None)
        self._update_power_status()
        return True, f"{nid} removed."

    def remove_wire(self, a, b):
        if not self.graph.has_edge(a, b):
            return False, "Wire not found."
        data = dict(self.graph.edges[a, b])
        self._history.append(('remove_wire', (a, b, data)))
        self.graph.remove_edge(a, b)
        self.edge_status.pop((a,b),None)
        self.edge_status.pop((b,a),None)
        self._update_power_status()
        return True, "Wire removed."

    def undo(self):
        if not self._history:
            return False, "Nothing to undo."
        action, data = self._history.pop()
        if action == 'add_node':
            nid = data
            for e in list(self.graph.edges(nid)):
                self.edge_status.pop((e[0],e[1]),None)
                self.edge_status.pop((e[1],e[0]),None)
            if nid in self.graph: self.graph.remove_node(nid)
            self.positions.pop(nid,None); self.node_types.pop(nid,None)
            self.node_status.pop(nid,None); self.node_watts.pop(nid,None)
        elif action == 'add_wire':
            a, b = data
            if self.graph.has_edge(a,b): self.graph.remove_edge(a,b)
            self.edge_status.pop((a,b),None); self.edge_status.pop((b,a),None)
        elif action == 'remove_node':
            nid, pos, ntype, watts, saved_edges = data
            load = watts / 1_000_000
            self.graph.add_node(nid, load=load, node_type=ntype)
            self.positions[nid]=pos; self.node_types[nid]=ntype
            self.node_status[nid]='offline'; self.node_watts[nid]=watts
            for e in saved_edges:
                a,b,edata = e
                if a in self.graph and b in self.graph:
                    self.graph.add_edge(a,b,**edata)
                    self.edge_status[(a,b)]='active'
        elif action == 'remove_wire':
            a, b, edata = data
            if a in self.graph and b in self.graph:
                self.graph.add_edge(a,b,**edata)
                self.edge_status[(a,b)]='active'
        self._update_power_status()
        return True, "Undo successful."

    def _dist(self, a, b):
        x1,y1=self.positions[a]; x2,y2=self.positions[b]
        return float(np.sqrt((x2-x1)**2+(y2-y1)**2))

    def _update_power_status(self):
        for node in list(self.graph.nodes):
            if node == 'substation':
                self.node_status[node] = 'powered'; continue
            try:    powered = nx.has_path(self.graph, node, 'substation')
            except: powered = False
            self.node_status[node] = 'powered' if powered else 'offline'
        self._check_overload()

    def _check_overload(self):
        total = sum(self.graph.nodes[n].get('load',0)
                    for n in self.graph.nodes
                    if self.node_status.get(n)=='powered' and n!='substation')
        self.graph.nodes['substation']['load'] = total
        self.node_status['substation'] = 'overloaded' if total > SUBSTATION_CAPACITY else 'powered'

    def get_voltage_at(self, nid):
        """Estimate voltage at node based on path resistance from substation."""
        if nid == 'substation': return SUBSTATION_VOLTAGE
        if self.node_status.get(nid) != 'powered': return 0
        try:
            path = nx.shortest_path(self.graph, 'substation', nid, weight='resistance')
            total_r = sum(self.graph.edges[path[i],path[i+1]].get('resistance',0)
                          for i in range(len(path)-1))
            load_mw = self.graph.nodes[nid].get('load', 0)
            voltage_drop = load_mw * 1000 * total_r
            return max(0, SUBSTATION_VOLTAGE - voltage_drop)
        except: return 0

    def get_total_load(self):      return self.graph.nodes['substation'].get('load', 0.0)
    def get_capacity(self):        return SUBSTATION_CAPACITY
    def get_articulation_points(self): return list(nx.articulation_points(self.graph))
    def get_bridges(self):         return list(nx.bridges(self.graph))
    def get_orphan_nodes(self):    return [n for n,s in self.node_status.items() if s=='offline' and n!='substation']
    def has_cycles(self):
        try: nx.find_cycle(self.graph); return True
        except nx.NetworkXNoCycle: return False
    def get_powered_houses(self):  return sum(1 for n,s in self.node_status.items() if s=='powered' and self.node_types.get(n)=='house')
    def get_total_houses(self):    return sum(1 for t in self.node_types.values() if t=='house')
    def get_reliability_score(self):
        """
        PEC-based reliability scoring (out of 100):
          - 30 pts: Voltage quality — all powered houses within ±10% of nominal (PEC 2.30)
          - 20 pts: Load factor — substation below 80% capacity (PEC Rule 1.050 / ERC)
          - 25 pts: N-1 redundancy — no articulation points or bridges (ERC Grid Code)
          - 15 pts: Service coverage — all houses powered
          - 10 pts: Proper pole usage — no excessively long direct runs (PEC 2.30.040)
        """
        if self.get_total_houses() == 0:
            return 0

        score = 0
        houses = [n for n, t in self.node_types.items() if t == 'house']
        powered_houses = [n for n in houses if self.node_status.get(n) == 'powered']

        # ── 1. Voltage quality (30 pts) — PEC 2.30 ±10% of nominal ──
        V_NOM   = SUBSTATION_VOLTAGE
        V_MIN   = V_NOM * 0.90   # 12,420 V
        V_MAX   = V_NOM * 1.10   # 15,180 V
        if powered_houses:
            in_range = sum(1 for n in powered_houses
                           if V_MIN <= self.get_voltage_at(n) <= V_MAX)
            score += 30 * (in_range / len(powered_houses))
        else:
            score += 0

        # ── 2. Load factor (20 pts) — soft cap at 80% (PEC Rule 1.050) ──
        lr = self.get_total_load() / SUBSTATION_CAPACITY
        if lr <= 0.80:
            score += 20
        elif lr <= 1.00:
            score += max(0, 20 - (lr - 0.80) / 0.20 * 20)
        else:
            score += 0   # overloaded — no points

        # ── 3. N-1 redundancy (25 pts) — ERC Grid Code ──
        aps = len(self.get_articulation_points())
        brs = len(self.get_bridges())
        ap_penalty  = min(25, aps * 6)
        br_penalty  = min(15, brs * 3)
        score += max(0, 25 - ap_penalty - br_penalty)

        # ── 4. Service coverage (15 pts) ──
        coverage = self.get_powered_houses() / max(self.get_total_houses(), 1)
        score += 15 * coverage

        # ── 5. Proper pole usage (10 pts) — PEC 2.30.040 ──
        #    Penalize direct house↔substation or house↔house edges that
        #    exceed DEFAULT_WIRE_LENGTH (180 px) without a pole in between.
        long_direct = 0
        for a, b in self.graph.edges():
            ta = self.node_types.get(a, '')
            tb = self.node_types.get(b, '')
            no_pole = 'pole' not in (ta, tb)
            not_sub = 'substation' not in (a, b)
            dist    = self._dist(a, b)
            if no_pole and not_sub and dist > DEFAULT_WIRE_LENGTH:
                long_direct += 1
        score += max(0, 10 - long_direct * 5)

        return max(0, min(100, round(score)))

    def get_pec_violations(self):
        """Returns a list of PEC violation strings for display in the UI."""
        violations = []
        houses = [n for n, t in self.node_types.items() if t == 'house']
        powered_houses = [n for n in houses if self.node_status.get(n) == 'powered']

        V_NOM = SUBSTATION_VOLTAGE
        V_MIN = V_NOM * 0.90
        V_MAX = V_NOM * 1.10

        # Voltage violations — PEC 2.30
        for n in powered_houses:
            v = self.get_voltage_at(n)
            if v < V_MIN:
                violations.append(f"⚡ PEC 2.30: {n} undervoltage ({v/1000:.2f}kV < {V_MIN/1000:.2f}kV min)")
            elif v > V_MAX:
                violations.append(f"⚡ PEC 2.30: {n} overvoltage ({v/1000:.2f}kV > {V_MAX/1000:.2f}kV max)")

        # Load factor — PEC Rule 1.050
        lr = self.get_total_load() / SUBSTATION_CAPACITY
        if lr > 1.00:
            violations.append(f"🔴 PEC 1.050: Substation OVERLOADED ({lr*100:.1f}% of rated capacity)")
        elif lr > 0.80:
            violations.append(f"🟠 PEC 1.050: Load exceeds 80% continuous limit ({lr*100:.1f}%)")

        # Articulation points — ERC Grid Code N-1
        aps = self.get_articulation_points()
        for ap in aps:
            violations.append(f"🔴 ERC N-1: {ap} is a single point of failure (articulation point)")

        # Bridges — ERC Grid Code
        brs = self.get_bridges()
        for br in brs:
            violations.append(f"🟠 ERC N-1: Wire {br[0]} ↔ {br[1]} is a bridge (no redundant path)")

        # Long direct runs — PEC 2.30.040
        for a, b in self.graph.edges():
            ta = self.node_types.get(a, '')
            tb = self.node_types.get(b, '')
            if 'pole' not in (ta, tb) and 'substation' not in (a, b):
                dist = self._dist(a, b)
                if dist > DEFAULT_WIRE_LENGTH:
                    violations.append(f"🟡 PEC 2.30.040: Long direct run {a}↔{b} ({dist:.0f}px) — add a pole")

        # Unpowered houses
        offline = [n for n in houses if self.node_status.get(n) == 'offline']
        for n in offline:
            violations.append(f"⚫ Service: {n} has no power connection")

        return violations

    def to_dict(self):
        nodes = [{'id':nid,'x':x,'y':y,'type':self.node_types.get(nid,'house'),
                  'status':self.node_status.get(nid,'offline'),
                  'watts':self.node_watts.get(nid,500)}
                 for nid,(x,y) in self.positions.items()]
        edges = [{'from':a,'to':b,
                  'status':self.edge_status.get((a,b),self.edge_status.get((b,a),'active'))}
                 for a,b in self.graph.edges()]
        return {'nodes':nodes,'edges':edges}
