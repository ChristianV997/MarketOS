import pytest

from scripts import benchmark_public_market_projection as bench


def test_benchmark_compares_equal_outputs_without_network(monkeypatch):
    build = bench.cli.build_public_market_benchmark

    def offline(candidates, *, allow_network):
        assert allow_network is False
        return build(candidates, allow_network=False)

    monkeypatch.setattr(bench.cli, "build_public_market_benchmark", offline)
    result = bench.benchmark(2)
    assert result["outputs_equal"] and result["candidates"] > 0
    assert set(result["timings"]) == {"cli", "single_pass"}
    for sample in result["timings"].values():
        assert sample["p95_ms"] >= sample["p50_ms"] > 0


def test_different_recommendation_invalidates_timing(monkeypatch):
    original = bench.single_pass

    def incorrect(report):
        result = original(report)
        result["opportunity_synthesis"]["overall_recommendation"] = "invalid"
        return result

    monkeypatch.setattr(bench, "single_pass", incorrect)
    with pytest.raises(ValueError, match="output mismatch"):
        bench.benchmark(1)


@pytest.mark.parametrize("count", [0, 1001])
def test_iteration_bounds(count):
    with pytest.raises(ValueError, match="iterations"):
        bench.benchmark(count)
