"""The architecture's rules, as tests: layering, ontology ownership, the module interface,
and that three sectors run on one core. See docs/architecture."""
import ast
import json
from pathlib import Path

import pytest

from cii import api, datasets, graph, modules, ontology
from cii.adapters import ADAPTERS
from cii.catalog import load_catalog
from cii.collect import Collector
from cii.ontology import Extension, Ontology, OntologyError
from cii.raw import RawStore
from cii.store import EvidenceStore

from test_adapters import SECRET, Api

SRC = Path(__file__).parent.parent / "src" / "cii"
# Lower layers never import higher ones. A module's layer is the first entry that matches.
LAYERS = [
    ("foundation", {"models", "raw", "ontology"}),
    ("catalog", {"catalog", "planner", "coverage"}),
    ("evidence", {"store", "assess", "graph", "modules", "query"}),
    ("integration", {"regkg", "collect", "adapters", "datasets", "changes"}),
    ("modules", {"sectors", "engines", "chem"}),
    ("application", {"api", "dashboard", "cli", "evaluate"}),
]
RANK = {name: i for i, (_, names) in enumerate(LAYERS) for name in names}


def imports(path: Path):
    """(top-level cii module imported, was it at module level?) for one file."""
    tree = ast.parse(path.read_text())
    top = {id(n) for n in tree.body}
    depth = len(path.relative_to(SRC).parts)          # 1 for cii/x.py, 2 for cii/pkg/x.py
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level:
            if node.level == depth:                    # reaches up to cii itself
                names = [node.module.split(".")[0]] if node.module else [a.name for a in node.names]
            else:                                      # a sibling inside the same package
                names = [path.relative_to(SRC).parts[0]]
        elif (node.module or "").startswith("cii."):
            names = [node.module.split(".")[1]]
        else:
            continue
        for n in names:
            yield n, id(node) in top


def own_name(path: Path) -> str:
    return path.relative_to(SRC).parts[0].removesuffix(".py")


def test_every_source_file_belongs_to_a_layer_and_imports_only_downward():
    problems = []
    for path in sorted(SRC.rglob("*.py")):
        me = own_name(path)
        if me == "__init__":
            continue
        assert me in RANK, f"{path} belongs to no layer; add it to LAYERS and docs/architecture/DEPENDENCIES.md"
        for dep, at_top in imports(path):
            if dep == me or dep not in RANK:
                continue
            # Deferred imports are how the registry discovers modules; only module-level imports define layering.
            if at_top and RANK[dep] > RANK[me]:
                problems.append(f"{path.relative_to(SRC)} imports {dep} from a higher layer")
    assert not problems, "\n".join(problems)


def test_sector_and_engine_modules_never_import_each_other():
    files = [p for pkg in ("sectors", "engines") for p in (SRC / pkg).glob("*.py") if p.name != "__init__.py"]
    assert len(files) >= 4
    for path in files:
        deps = {d for d, _ in imports(path)}
        assert not deps & {"sectors", "engines", "api", "cli", "dashboard"}, f"{path.name} reaches into {deps}"


def test_three_sectors_and_one_engine_share_the_core():
    mods = modules.load_all()
    assert {"chem", "health", "energy"} <= {m.module_id for m in mods.values() if m.kind == "sector"}
    assert mods["cyber"].kind == "engine" and not mods["cyber"].sector_ids
    assert modules.check(load_catalog()) == []
    assert all(m.interface == modules.INTERFACE_VERSION for m in mods.values())
    # each extension term has exactly one owner, and the core is untouched
    assert ontology.ACTIVE.kinds["recall"] == "health" and ontology.ACTIVE.kinds["fuel"] == "energy"
    assert ontology.ACTIVE.kinds["vulnerability"] == "cyber" and ontology.ACTIVE.kinds["facility"] == "core"
    assert ontology.ACTIVE.predicate_owner["NAMED_IN"] == "core" and "recall" in ontology.ACTIVE.predicates["NAMED_IN"][1]
    assert set(ontology.CORE_PREDICATES) <= set(ontology.ACTIVE.predicates)


def test_an_extension_cannot_redefine_narrow_or_take_over_the_core():
    o = Ontology()
    o.register("a", Extension(kinds=frozenset({"widget"}), widen={"NAMED_IN": (set(), {"widget"})}))
    for bad in (Extension(kinds=frozenset({"facility"})),                                   # a core kind
                Extension(kinds=frozenset({"widget"})),                                     # another module's kind
                Extension(predicates={"OPERATES": ({"organization"}, {"facility"})}),        # a core predicate
                Extension(predicates={"MAKES": ({"organization"}, {"gizmo"})}),              # an undefined kind
                Extension(widen={"NAMED_IN": (set(), {"facility"})}),                        # widening to a kind it does not own
                Extension(kinds=frozenset({"judge"}), widen={"SAME_AS": ({"judge"}, set())}),  # a human-only judgement
                Extension(kinds=frozenset({"provision"}))):                                  # a reference kind
        with pytest.raises(OntologyError):
            o.register("b", bad)
    assert "b" not in o.extensions and o.kinds["facility"] == "core"
    assert ontology.HUMAN_ONLY == {"RELEVANT_TO_ACTIVITY", "SAME_AS"}


def test_one_owner_per_source_and_per_sector():
    modules.load_all()
    dup = modules.Module(module_id="dup", kind="sector", version="1", summary="", sector_ids=("health",))
    with pytest.raises(modules.ModuleError):
        modules.register(dup)
    b = modules.binding("openfda")
    clash = modules.Module(module_id="clash", kind="engine", version="1", summary="", datasets=(b,))
    with pytest.raises(modules.ModuleError):
        modules.register(clash)
    assert "dup" not in modules.load_all() and "clash" not in modules.load_all()


def test_energy_loads_through_the_same_machinery_as_health_and_cyber(tmp_path):
    cat, raw, store = load_catalog(), RawStore(tmp_path), EvidenceStore()
    c = Collector(cat, raw, Api(), ADAPTERS, live=True, env={"CII_EIA_KEY": SECRET})
    assert c.collect("ds-eia-open-data")["state"] == "complete"
    r = datasets.load(store, cat, raw, ADAPTERS, "ds-eia-open-data", created_by="test-loader")
    assert r["records"] == 2 and r["status"] == "candidate"
    plant = store.mint_entity("facility", "eia-plant", "99991")
    edges = graph.neighborhood(store, plant, statuses=graph.STATUSES)["edges"]
    assert {e["predicate"] for e in edges} == {"USES_FUEL", "LOCATED_IN"}
    other = store.mint_entity("facility", "eia-plant", "99992")
    facts = {f.key for f in graph.facts_for(store, other, statuses=graph.STATUSES)}
    assert "net_generation_as_reported" not in facts            # the source gave no value; none is invented
    (t,) = datasets.changes(cat, raw, ADAPTERS, "1999-01-01", None, ["energy"])["targets"]
    assert t["records_in_window"] == 2 and t["sectors"] == ["energy"]


def test_a_sector_application_serves_only_its_own_sector():
    cat = load_catalog()
    chem = api.Context(cat, only=["chem"])
    def data(ctx, target):
        return api.handle(ctx, "GET", target)[1]["data"]
    assert [s["sector_id"] for s in data(chem, "/v2/sectors")["items"]] == ["chem"]
    assert api.handle(chem, "GET", "/v2/sectors/chem")[0] == 200
    assert api.handle(chem, "GET", "/v2/sectors/health")[0] == 404        # same answer as an unknown sector
    assert api.handle(chem, "GET", "/v2/plan?sector=health")[0] == 404
    assert data(chem, "/v2/plan")["sectors"] == ["chem"]
    mods = {m["module_id"] for m in data(chem, "/v2/modules")["items"]}
    assert mods == {"chem", "cyber"}                                       # its own module, plus shared engines
    sources = {s["source_id"] for s in data(chem, "/v2/sources?limit=100")["items"]}
    assert "epa-tri" in sources and "openfda" not in sources
    assert len(data(api.Context(cat), "/v2/sectors?limit=100")["items"]) == 16
    with pytest.raises(ValueError):
        api.Context(cat, only=["nope"])


def test_the_ontology_endpoint_names_each_terms_owner():
    status, body = api.handle(api.Context(load_catalog()), "GET", "/v2/ontology")
    body = body["data"]
    assert status == 200 and body["kinds"]["recall"] == "health" and body["predicates"]["USES_FUEL"]["owner"] == "energy"
    assert body["predicates"]["SAME_AS"]["human_only"] and json.dumps(body)


def test_the_old_chem_import_path_still_works():
    from cii import chem
    from cii.sectors import chem as moved
    assert chem.load_facility_records is moved.load_facility_records and chem.FacilityRecord is moved.FacilityRecord
