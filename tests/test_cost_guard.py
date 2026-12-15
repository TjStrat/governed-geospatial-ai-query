from src.ai_query.cli import MockBigQueryClient
from src.ai_query.cost_guard import check_query_cost


def test_cost_guard_allows_query_under_cap():
    client = MockBigQueryClient(simulated_bytes=20 * 1024 * 1024)  # 20 MB
    est = check_query_cost(client, "SELECT 1", max_bytes=100 * 1024 * 1024)
    assert est.allowed is True
    assert est.bytes_processed == 20 * 1024 * 1024


def test_cost_guard_blocks_query_over_cap():
    client = MockBigQueryClient(simulated_bytes=2 * 1024 * 1024 * 1024)  # 2 GB
    est = check_query_cost(client, "SELECT * FROM big_table", max_bytes=500 * 1024 * 1024)
    assert est.allowed is False
    assert "exceeds limit" in est.message
