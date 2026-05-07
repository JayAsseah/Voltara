import random
import networkx as nx
import numpy as np


def run_disaster(grid, intensity=0.3, disaster_type='standard'):
    """
    Disaster simulation with loophole fixes:
    - Substation is PROTECTED from random knockout
    - Cascade failure: overloaded nodes trip neighbors
    - Typhoon mode: higher wire damage, lower node damage
    """
    log = []

    if disaster_type == 'typhoon':
        node_chance = intensity * 0.25   # typhoon damages wires more than buildings
        wire_chance = intensity * 0.75
        log.append("🌀 TYPHOON MODE — Strong winds and flooding strike the grid!")
    elif disaster_type == 'earthquake':
        node_chance = intensity * 0.6
        wire_chance = intensity * 0.5
        log.append("🌍 EARTHQUAKE — Ground shaking damages poles and lines!")
    else:
        node_chance = intensity * 0.4
        wire_chance = intensity * 0.4
        log.append("⚡ STANDARD DISASTER — Equipment failure across the grid!")

    knocked_out = []
    all_nodes = [n for n in grid.graph.nodes if n != 'substation']

    # Knock out nodes (substation is always protected)
    for node in all_nodes:
        if random.random() < node_chance:
            knocked_out.append(node)
            log.append(f"💥 {node} was knocked out.")

    # Knock out wires
    edges_to_remove = []
    for edge in list(grid.graph.edges()):
        if random.random() < wire_chance:
            edges_to_remove.append(edge)

    for edge in edges_to_remove:
        if grid.graph.has_edge(*edge):
            grid.graph.remove_edge(*edge)
            grid.edge_status.pop((edge[0], edge[1]), None)
            grid.edge_status.pop((edge[1], edge[0]), None)
            log.append(f"🔌 Wire between {edge[0]} ↔ {edge[1]} was severed.")

    # Remove knocked out nodes from graph
    for node in knocked_out:
        if node in grid.graph:
            edges = list(grid.graph.edges(node))
            for e in edges:
                grid.edge_status.pop((e[0], e[1]), None)
                grid.edge_status.pop((e[1], e[0]), None)
            grid.graph.remove_node(node)
            grid.positions.pop(node, None)
            grid.node_types.pop(node, None)

    # Update power status
    grid._update_power_status()

    # Cascade failure — loophole fix: overloaded substation trips neighbors
    cascade_log = _run_cascade(grid)
    log.extend(cascade_log)

    if len(log) == 1:
        log.append("✅ No components were damaged in this disaster.")

    return log


def _run_cascade(grid):
    """
    Cascade failure simulation.
    If substation is overloaded, it sheds load by disconnecting
    the highest-load branches until load drops below capacity.
    """
    log = []
    if grid.node_status.get('substation') != 'overloaded':
        return log

    log.append("⚠️ CASCADE FAILURE TRIGGERED — Substation overloaded!")

    attempts = 0
    while grid.get_total_load() > grid.get_capacity() and attempts < 10:
        # Find powered house with most connections to shed
        candidates = [
            n for n in grid.graph.nodes
            if grid.node_status.get(n) == 'powered' and n != 'substation'
        ]
        if not candidates:
            break

        # Shed the node furthest from substation (most hops)
        def hop_count(n):
            try:
                return nx.shortest_path_length(grid.graph, n, 'substation')
            except Exception:
                return 0

        victim = max(candidates, key=hop_count)
        edges = list(grid.graph.edges(victim))
        for e in edges:
            grid.edge_status.pop((e[0], e[1]), None)
            grid.edge_status.pop((e[1], e[0]), None)
        grid.graph.remove_node(victim)
        grid.positions.pop(victim, None)
        grid.node_types.pop(victim, None)
        grid.node_status.pop(victim, None)
        grid._update_power_status()
        log.append(f"🔴 Cascade: {victim} tripped off due to overload.")
        attempts += 1

    return log


def run_power_flow(grid):
    """
    DC power flow — calculates load on each wire.
    Loophole fix: handles cycles properly using NetworkX.
    """
    edge_loads = {}
    powered_nodes = {n for n, s in grid.node_status.items()
                     if s in ('powered', 'overloaded')}

    for edge in grid.graph.edges():
        node_a, node_b = edge
        if node_a not in powered_nodes or node_b not in powered_nodes:
            edge_loads[edge] = {'load': 0.0, 'resistance': 0.0, 'status': 'offline'}
            continue

        resistance = grid.graph.edges[edge].get('resistance', 1.0)

        try:
            temp = grid.graph.copy()
            temp.remove_edge(*edge)

            if nx.has_path(temp, node_a, 'substation'):
                downstream = node_b
            elif nx.has_path(temp, node_b, 'substation'):
                downstream = node_a
            else:
                downstream = None

            if downstream:
                try:
                    downstream_nodes = nx.node_connected_component(temp, downstream)
                except Exception:
                    downstream_nodes = set()
                downstream_load = sum(
                    grid.graph.nodes[n].get('load', 0)
                    for n in downstream_nodes
                    if n != 'substation'
                )
            else:
                downstream_load = 0.0

        except Exception:
            downstream_load = 0.0

        overloaded = downstream_load > (grid.get_capacity() * 0.4)
        edge_loads[edge] = {
            'load':        downstream_load,
            'resistance':  resistance,
            'voltage_drop': downstream_load * resistance * 1000,
            'status':      'overloaded' if overloaded else 'active',
        }

    return edge_loads


def generate_risk_report(grid):
    """Risk ranking with loophole fix: orphan nodes scored separately."""
    aps     = set(grid.get_articulation_points())
    bridges = set(map(tuple, grid.get_bridges()))
    report  = []

    for node in grid.graph.nodes:
        if node == 'substation':
            continue

        ntype   = grid.node_types.get(node, 'unknown')
        status  = grid.node_status.get(node, 'offline')
        is_ap   = node in aps
        load    = grid.graph.nodes[node].get('load', 0)
        degree  = grid.graph.degree(node)
        conn_br = sum(1 for b in bridges if node in b)

        score = 0
        if is_ap:        score += 50
        score += conn_br * 20
        score += degree  * 5
        score += load    * 10000
        if status == 'offline': score -= 10

        risk_level = (
            "🔴 Critical" if score >= 70 else
            "🟠 High"     if score >= 40 else
            "🟡 Medium"   if score >= 20 else
            "🟢 Low"
        )

        report.append({
            'Node':                node,
            'Type':                ntype.capitalize(),
            'Status':              status.capitalize(),
            'Articulation Point':  '✅ Yes' if is_ap else '❌ No',
            'Connected Bridges':   conn_br,
            'Connections':         degree,
            'Risk Score':          round(score, 2),
            'Risk Level':          risk_level,
        })

    report.sort(key=lambda x: x['Risk Score'], reverse=True)
    return report
