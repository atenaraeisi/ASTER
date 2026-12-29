COMMUNITY = "57231666d8870083ef41bc341e8d5fd708d2cded+aster.1"
REFERENCES = {
    "QS-CaQR": "b44f773eac95ec69a0293a7d5428198c0fa79e21",
    "CaQR": "0b935d962bffa6e845f2b9548b768f2f558cbe18",
    "DQCC": "88e39cf39ec6169fdacebb38faf076c9166209a0",
    "GidNET": "1a578ae10aec1f1935161643e65dc08208f97a42",
}


def fingerprint(circuit):
    from ..circuits.canonical import normalized_sha256
    from ..circuits.normalization import normalize_circuit
    return normalized_sha256(normalize_circuit(circuit).circuit)


def import_plan(record, source):
    """Bind the plan to the exact source bytes before modern materialization."""
    from ..compiler import StaticPlanMaterializer
    from ..core import ReusePlan

    generator = record.get("generator")
    if generator == "QiskitReuse":
        valid = (record.get("revision") == COMMUNITY
                 and record.get("generator_qiskit") == "2.6.3"
                 and record.get("mode") in ("default", "normal", "dual")
                 and record.get("seed") is None)
    else:
        valid = (generator in REFERENCES and record.get("revision") == REFERENCES[generator]
                 and record.get("generator_qiskit") == "0.45.3"
                 and type(record.get("seed")) is int)
    if (not valid or record.get("schema") != "aster.plan.v1"
            or record.get("source_sha256") != source.raw_sha256
            or record.get("normalized_sha256") != fingerprint(source.circuit)):
        raise ValueError("unrecognized reference or mismatched source")
    plan = ReusePlan.from_chains(record["chains"])
    StaticPlanMaterializer(source.circuit).materialize(plan)
    return plan
