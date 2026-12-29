"""Fixed-subgraph physical evaluation on the pinned modern Qiskit stack."""
from dataclasses import dataclass
from time import perf_counter

import networkx as nx

from .backend import RouteObservation, RoutingFailure, _seed

VERSION = "2.6.3"
BASIS = ("rz", "sx", "x", "cx")


@dataclass(frozen=True)
class ModernObservation(RouteObservation):
    audit: dict

    def swap_checkpoint_count(self):
        return self.audit["inserted_swaps"]

    def to_dict(self):
        return {**super().to_dict(), "physical_audit": self.audit}


def bfs_subset(device, width):
    """Deterministic connected prefix, independent of plan and objective."""
    graph = nx.Graph()
    graph.add_nodes_from(device.physical_qubits)
    graph.add_edges_from(device.get_edges())
    for start in sorted(graph):
        if len(nx.node_connected_component(graph, start)) >= width > 0:
            return tuple(list(nx.bfs_tree(graph, start, sort_neighbors=sorted))[:width])
    raise ValueError("no sufficiently large connected physical component")


class FixedWidthSabreRouter:
    def __init__(self, device, allowed, *, level):
        from qiskit.transpiler import CouplingMap

        ids = tuple(allowed)
        if level not in (2, 3) or type(level) is not int:
            raise ValueError("expected optimization level 2 or 3")
        if (not ids or any(type(i) is not int or i not in device.physical_qubits for i in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("invalid physical IDs")
        local = {physical: index for index, physical in enumerate(ids)}
        self.edges = tuple(sorted((a, b) for a, b in device.get_edges()
                                  if a in local and b in local))
        self.subgraph = CouplingMap()
        for index in range(len(ids)):
            self.subgraph.add_physical_qubit(index)
        for a, b in self.edges:
            self.subgraph.add_edge(local[a], local[b])
        if not self.subgraph.is_connected() or not self.subgraph.is_symmetric:
            raise ValueError("require connected bidirectional induced subgraph")
        self.allowed = ids
        self.level = level
        self.device_size = device.size()

    def route(self, circuit, *, seed):
        import qiskit
        from qiskit.transpiler import AnalysisPass, PassManager, generate_preset_pass_manager
        from qiskit.transpiler.passes import SabreLayout

        _seed(seed)
        if qiskit.__version__ != VERSION:
            raise RuntimeError(f"requires qiskit=={VERSION}")
        ids = self.allowed
        declared = circuit.num_qubits
        if declared < len(ids):
            raise ValueError("allowed set exceeds materialized width")
        if declared > len(ids):
            # StaticPlanMaterializer appends inactive singleton wires at the end.
            # Never erase a gate, measurement or barrier to meet the cap.
            from qiskit.converters import circuit_to_dag, dag_to_circuit
            dag = circuit_to_dag(circuit)
            tail = dag.qubits[len(ids):]
            if not set(tail).issubset(dag.idle_wires()):
                raise ValueError("non-idle wire outside allowed width")
            dag.remove_qubits(*tail)
            circuit = dag_to_circuit(dag)
        if any(item.is_control_flow() for item in circuit.data):
            raise ValueError("control flow outside static-plan evaluation")
        start = perf_counter()
        snapshots = {}

        class Inspect(AnalysisPass):
            def __init__(self, stage):
                super().__init__()
                self.stage = stage

            def run(self, dag):
                if dag.num_qubits() != len(ids):
                    raise RoutingFailure("unexpected physical width")
                swaps = dag.count_ops().get("swap", 0)
                if self.stage == "pre_layout" and swaps:
                    raise RoutingFailure("ambiguous logical SWAP before layout")
                used = {ids[dag.find_bit(q).index] for node in dag.op_nodes()
                        if node.name != "barrier" for q in node.qargs}
                snapshots[self.stage] = (swaps, sorted(used))

        pm = generate_preset_pass_manager(
            optimization_level=self.level, coupling_map=self.subgraph,
            basis_gates=list(BASIS), layout_method="sabre", routing_method="sabre",
            seed_transpiler=seed,
        )
        # SABRE can perform the entire routing during layout. Pin trial counts
        # independently of host CPU count and bypass perfect-layout shortcuts.
        pm.layout = PassManager([Inspect("pre_layout"), SabreLayout(
            self.subgraph, seed=seed, layout_trials=20, swap_trials=20, max_iterations=2
        )])
        pm.post_routing = PassManager([Inspect("post_routing")])
        out = pm.run(circuit.decompose(gates_to_decompose=["swap"]))
        duration = perf_counter() - start
        if out.num_qubits != len(ids) or set(snapshots) != {"pre_layout", "post_routing"}:
            raise RoutingFailure("incomplete physical audit")
        swaps, routed_ids = snapshots["post_routing"]
        touched = set()
        for item in out.data:
            if item.operation.name == "barrier":
                continue
            physical = tuple(ids[out.find_bit(q).index] for q in item.qubits)
            if len(physical) > 1 and physical not in self.edges:
                raise RoutingFailure("off-topology gate")
            touched.update(physical)
        final = dict(out.count_ops())
        if set(final) - set(BASIS) - {"barrier", "measure", "reset"}:
            raise RoutingFailure("non-native output operation")
        audit = dict(declared_width=declared, inserted_swaps=swaps, qiskit=VERSION, optimization_level=self.level, basis=list(BASIS),
                     layout="SabreLayout", routing="sabre", layout_trials=20,
                     swap_trials=20, max_iterations=2, device_size=self.device_size,
                     allowed_ids=list(ids), directed_edges=list(self.edges),
                     post_routing_ids=routed_ids, final_ids=sorted(touched),
                     swap_checkpoint="post_routing_before_translation",
                     final_two_qubit_gates=final.get("cx", 0),
                     resets=final.get("reset", 0), measurements=final.get("measure", 0))
        return ModernObservation(out, seed, swaps, out.depth(), duration, final, audit)
