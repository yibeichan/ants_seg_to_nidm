"""The converter records the versions of the software that produced the stats.

The ANTs SoftwareAgent carries nidm:softwareVersion (NIDM_0000122) and the
BIDS app that ran it is a second SoftwareAgent with its own version. Without
the options the converter writes no version at all rather than a guess.
"""
from rdflib import Graph, Literal, RDF, URIRef, XSD

from ants_seg_to_nidm._pynidm import Constants
from conftest import run_main

SOFTWARE_VERSION = URIRef("http://purl.org/nidash/nidm#NIDM_0000122")
ANTS = URIRef(Constants.ANTS)
NEURO_SOFT = URIRef(str(Constants.NIDM_NEUROIMAGING_ANALYSIS_SOFTWARE))
SOFTWARE_AGENT = URIRef("http://www.w3.org/ns/prov#SoftwareAgent")
DCT_TITLE = URIRef("http://purl.org/dc/terms/title")


def _convert(monkeypatch, tmp_path, stats_files, *extra, nidm_in=None, name="nidm.ttl"):
    out = tmp_path / "out" / name
    argv = ["-f", stats_files, "-subjid", "sub-0050002", "-o", str(out), *extra]
    if nidm_in is not None:
        argv += ["--nidm", str(nidm_in), "--forcenidm"]
    assert run_main(monkeypatch, argv) == 0
    graph = Graph()
    graph.parse(str(out), format="turtle")
    return graph


def _ants_agents(graph):
    return list(graph.subjects(NEURO_SOFT, ANTS))


def _app_agents(graph):
    return [a for a in graph.subjects(RDF.type, SOFTWARE_AGENT)
            if (a, DCT_TITLE, Literal("ants-nidm_bidsapp", datatype=XSD.string)) in graph]


def test_versions_are_recorded_on_the_software_agents(monkeypatch, tmp_path, stats_files):
    graph = _convert(monkeypatch, tmp_path, stats_files,
                     "--ants-version", "0.6.1", "--app-version", "0.2.3")

    (ants_agent,) = _ants_agents(graph)
    assert list(graph.objects(ants_agent, SOFTWARE_VERSION)) == [
        Literal("0.6.1", datatype=XSD.string)]
    (app_agent,) = _app_agents(graph)
    assert list(graph.objects(app_agent, SOFTWARE_VERSION)) == [
        Literal("0.2.3", datatype=XSD.string)]
    # both agents are associated with the stats activity
    activity = next(graph.subjects(
        URIRef("http://www.w3.org/ns/prov#qualifiedAssociation"), None))
    agents = {graph.value(b, URIRef("http://www.w3.org/ns/prov#agent"))
              for b in graph.objects(activity, URIRef("http://www.w3.org/ns/prov#qualifiedAssociation"))}
    assert {ants_agent, app_agent} <= agents


def test_no_version_is_written_when_none_is_given(monkeypatch, tmp_path, stats_files):
    graph = _convert(monkeypatch, tmp_path, stats_files)

    assert len(_ants_agents(graph)) == 1
    assert list(graph.subject_objects(SOFTWARE_VERSION)) == []
    assert _app_agents(graph) == []


def test_only_the_given_version_is_written(monkeypatch, tmp_path, stats_files):
    graph = _convert(monkeypatch, tmp_path, stats_files, "--ants-version", "0.6.1")

    assert [str(o) for o in graph.objects(None, SOFTWARE_VERSION)] == ["0.6.1"]
    assert _app_agents(graph) == []


def _input_with_ants_agent(tmp_path, version):
    graph = Graph()
    agent = URIRef("http://iri.nidash.org/old-ants-agent")
    graph.add((agent, RDF.type, SOFTWARE_AGENT))
    graph.add((agent, NEURO_SOFT, ANTS))
    if version:
        graph.add((agent, SOFTWARE_VERSION, Literal(version, datatype=XSD.string)))
    path = tmp_path / "input.ttl"
    graph.serialize(destination=str(path), format="turtle")
    return path, agent


def test_an_existing_agent_with_another_version_is_not_given_a_second_version(
        monkeypatch, tmp_path, stats_files):
    nidm_in, old = _input_with_ants_agent(tmp_path, "0.5.0")
    graph = _convert(monkeypatch, tmp_path, stats_files,
                     "--ants-version", "0.6.1", nidm_in=nidm_in)

    assert [str(o) for o in graph.objects(old, SOFTWARE_VERSION)] == ["0.5.0"]
    new = [a for a in _ants_agents(graph) if a != old]
    assert len(new) == 1
    assert [str(o) for o in graph.objects(new[0], SOFTWARE_VERSION)] == ["0.6.1"]


def test_an_existing_agent_with_the_same_version_is_reused(monkeypatch, tmp_path, stats_files):
    nidm_in, old = _input_with_ants_agent(tmp_path, "0.6.1")
    graph = _convert(monkeypatch, tmp_path, stats_files,
                     "--ants-version", "0.6.1", nidm_in=nidm_in)

    assert _ants_agents(graph) == [old]
    assert [str(o) for o in graph.objects(old, SOFTWARE_VERSION)] == ["0.6.1"]


def test_an_unversioned_existing_agent_is_left_unversioned(monkeypatch, tmp_path, stats_files):
    nidm_in, old = _input_with_ants_agent(tmp_path, None)
    graph = _convert(monkeypatch, tmp_path, stats_files,
                     "--ants-version", "0.6.1", nidm_in=nidm_in)

    assert list(graph.objects(old, SOFTWARE_VERSION)) == []
    new = [a for a in _ants_agents(graph) if a != old]
    assert [str(o) for o in graph.objects(new[0], SOFTWARE_VERSION)] == ["0.6.1"]
