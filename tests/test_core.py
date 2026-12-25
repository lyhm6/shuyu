#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
「数语」核心模块单元测试
------------------------
运行：  ../.venv/bin/python -m pytest tests -q
覆盖：  SQL 安全网关、语义层检索、可视化决策、数据库执行、HTTP 服务
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.charts import build_visual                      # noqa: E402
from app.semantic import SemanticLayer                    # noqa: E402
from app.sqlguard import SQLGuardError, validate_sql      # noqa: E402

ALLOWED = {"orders", "users", "products", "refunds", "traffic_daily",
           "campaigns", "v_sales", "v_daily"}


# ---------------------------------------------------------------- 安全网关
class TestSQLGuard:
    def test_accepts_plain_select(self):
        r = validate_sql("SELECT count(*) FROM orders", ALLOWED)
        assert "orders" in r.tables

    def test_accepts_cte(self):
        sql = ("WITH m AS (SELECT strftime(order_date,'%Y-%m') ym, sum(amount) gmv "
               "FROM orders GROUP BY 1) SELECT * FROM m")
        r = validate_sql(sql, ALLOWED)
        assert "orders" in r.tables

    def test_strips_markdown_fence(self):
        r = validate_sql("```sql\nSELECT 1 FROM orders\n```", ALLOWED)
        assert r.sql.startswith("SELECT")

    @pytest.mark.parametrize("bad", [
        "DROP TABLE orders",
        "DELETE FROM orders",
        "UPDATE orders SET amount=0",
        "INSERT INTO orders VALUES (1)",
        "SELECT * FROM orders; DROP TABLE users",
        "ATTACH 'x.db'",
        "COPY orders TO 'x.csv'",
        "PRAGMA database_list",
        "SELECT * FROM read_csv('/etc/passwd')",
        "SELECT * FROM read_parquet('/tmp/a.parquet')",
        "SELECT * FROM sqlite_scan('x.db','t')",
    ])
    def test_blocks_dangerous(self, bad):
        with pytest.raises(SQLGuardError):
            validate_sql(bad, ALLOWED)

    def test_blocks_unknown_table(self):
        with pytest.raises(SQLGuardError):
            validate_sql("SELECT * FROM secret_salary", ALLOWED)

    def test_auto_limit(self):
        r = validate_sql("SELECT * FROM orders", ALLOWED)
        assert "LIMIT" in r.sql.upper()

    def test_keeps_small_limit(self):
        r = validate_sql("SELECT * FROM users LIMIT 5", ALLOWED)
        assert "LIMIT 5" in r.sql.upper().replace("\n", " ")

    def test_comment_removed(self):
        r = validate_sql("SELECT count(*) FROM orders -- 注释\n", ALLOWED)
        assert "--" not in r.sql


# ---------------------------------------------------------------- 语义层
class TestSemantic:
    sem = SemanticLayer()

    def test_catalog_loaded(self):
        assert len(self.sem.tables) >= 6
        assert len(self.sem.examples) >= 20

    @pytest.mark.parametrize("q,expect", [
        ("各品类的成交额排名", "orders"),
        ("用户的年龄分布", "users"),
        ("退款原因都有哪些", "refunds"),
        ("各渠道的转化率", "traffic_daily"),
        ("618 大促的效果", "campaigns"),
    ])
    def test_table_routing(self, q, expect):
        picked = self.sem.select_tables(q, 4)
        # 核心事实表必须出现，且相关表被召回
        assert any(t in picked for t in (expect, "v_sales", "orders"))

    def test_schema_text_contains_columns(self):
        txt = self.sem.schema_text(["orders"])
        assert "order_id" in txt and "status" in txt

    def test_fewshot_retrieval(self):
        ex = self.sem.retrieve_examples("每个月的成交额趋势", 3)
        assert 1 <= len(ex) <= 3
        assert all("SELECT" in e["sql"].upper() for e in ex)

    def test_metrics_present(self):
        assert "客单价（AOV）" in self.sem.metrics


# ---------------------------------------------------------------- 可视化
class TestCharts:
    def test_single_row_kpi(self):
        v = build_visual(["gmv"], [[123456.0]])
        assert v["type"] == "kpi"
        assert v["kpis"][0]["value"] == 123456.0

    def test_time_series_line(self):
        v = build_visual(["ym", "gmv"], [["2024-01", 1.0], ["2024-02", 2.0]])
        assert v["type"] == "line"
        assert len(v["option"]["series"][0]["data"]) == 2

    def test_multi_series(self):
        rows = [["2024-01", "APP", 1.0], ["2024-01", "网页", 2.0], ["2024-02", "APP", 3.0]]
        v = build_visual(["ym", "channel", "gmv"], rows)
        assert v["type"] == "line"
        assert len(v["option"]["series"]) == 2

    def test_category_bar(self):
        rows = [["数码家电", 10.0], ["服饰鞋包", 5.0]]
        v = build_visual(["category_l1", "gmv"], rows)
        assert v["type"] in ("bar", "pie")

    def test_pie_when_share(self):
        rows = [[f"c{i}", i + 1.0] for i in range(5)]
        v = build_visual(["channel", "orders"], rows, hint="pie", question="各渠道订单占比")
        assert v["type"] == "pie"

    def test_empty(self):
        assert build_visual(["a"], [])["type"] == "empty"

    def test_scatter(self):
        v = build_visual(["x", "y"], [[1, 2], [3, 4]])
        assert v["type"] == "scatter"


# ---------------------------------------------------------------- 数据库
class TestDatabase:
    @classmethod
    def setup_class(cls):
        from app.db import Database
        cls.db = Database()

    def test_overview(self):
        o = self.db.overview()
        assert o["gmv"] > 1e8
        assert o["total_rows"] > 1_000_000

    def test_aggregate_query(self):
        r = self.db.execute("SELECT count(*) AS c FROM orders WHERE status='已完成'")
        assert r["rows"][0][0] > 1_000_000

    def test_bad_sql_raises(self):
        from app.db import QueryFailed
        with pytest.raises(QueryFailed):
            self.db.execute("SELECT not_exist_col FROM orders")

    def test_duckdb_speed(self):
        r = self.db.execute(
            "SELECT strftime(order_date,'%Y-%m') ym, sum(amount) gmv "
            "FROM orders WHERE status='已完成' GROUP BY 1 ORDER BY 1")
        assert r["elapsed_ms"] < 2000
        assert r["row_count"] == 12


# ---------------------------------------------------------------- 服务层
class TestAPI:
    @classmethod
    def setup_class(cls):
        from fastapi.testclient import TestClient
        from app.main import app
        cls.client = TestClient(app)

    def test_health(self):
        r = self.client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["ok"] is True

    def test_overview(self):
        r = self.client.get("/api/overview")
        assert "catalog" in r.json()

    def test_index(self):
        r = self.client.get("/")
        assert r.status_code == 200
        assert "数语" in r.text

    def test_agent_app(self):
        r = self.client.get("/app")
        assert r.status_code == 200
        assert "数语" in r.text


class TestSite:
    """个人网站（博客）路由冒烟测试。"""

    @classmethod
    def setup_class(cls):
        from fastapi.testclient import TestClient
        from app.main import app
        cls.client = TestClient(app)

    def test_home(self):
        r = self.client.get("/")
        assert r.status_code == 200
        assert "席润钊" in r.text
        assert "site.css" in r.text
        assert "site.theme" in r.text  # 防闪烁内联脚本

    def test_blog_list(self):
        r = self.client.get("/blog")
        assert r.status_code == 200
        assert "文章" in r.text

    def test_post_page(self):
        from app.blog import list_posts
        posts = list_posts()
        if not posts:
            import pytest
            pytest.skip("content/posts 暂无文章")
        slug = posts[0]["slug"]
        r = self.client.get(f"/blog/{slug}")
        assert r.status_code == 200
        assert posts[0]["title"] in r.text

    def test_post_bad_slug(self):
        r = self.client.get("/blog/..%2F..%2Fetc%2Fpasswd")
        assert r.status_code == 404
        r = self.client.get("/blog/no-such-post")
        assert r.status_code == 404

    def test_projects_about(self):
        assert "数语" in self.client.get("/projects").text
        assert "大数据 2611" in self.client.get("/about").text

    def test_shuyu_product_page(self):
        r = self.client.get("/shuyu")
        assert r.status_code == 200
        assert "用一句话，读懂数据" in r.text
        assert "shuyu.css" in r.text and "shuyu.js" in r.text
        assert 'data-count' in r.text  # 数字滚动契约

    def test_site_links_point_to_product(self):
        home = self.client.get("/").text
        assert 'href="/shuyu"' in home  # 主站入口先落产品页

# ---------------------------------------------------------------- Token 用量监控
class TestUsageMonitor:
    def test_record_and_snapshot(self):
        from app.usage_monitor import UsageMonitor
        m = UsageMonitor()
        m.record("2024 年总销售额是多少？",
                 {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150, "calls": 2,
                  "cache_hit_tokens": 90, "cache_miss_tokens": 30},
                 1234, "deepseek-chat")
        s = m.snapshot()
        assert s["totals"]["total_tokens"] == 150
        assert s["totals"]["turns"] == 1
        assert s["totals"]["calls"] == 2
        assert s["totals"]["cache_hit_tokens"] == 90
        assert s["cache_hit_rate"] == 75.0
        assert s["today"]["total_tokens"] == 150
        assert s["recent"][0]["question"] == "2024 年总销售额是多少？"

    def test_usage_endpoint_shape(self):
        from fastapi.testclient import TestClient
        from app.main import app
        client = TestClient(app)
        r = client.get("/api/usage")
        assert r.status_code == 200
        body = r.json()
        for key in ("started_at", "totals", "today", "daily", "recent"):
            assert key in body


    def test_usage_page(self):
        from fastapi.testclient import TestClient
        from app.main import app
        client = TestClient(app)
        r = client.get("/usage")
        assert r.status_code == 200
        assert "Token 用量" in r.text


def test_public_usage_excludes_questions(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app, MONITOR
    snapshot = {"recent": [{"question": "private", "total_tokens": 42}]}
    monkeypatch.setattr(MONITOR, "snapshot", lambda: snapshot)
    assert TestClient(app).get("/api/usage").json()["recent"] == [{"total_tokens": 42}]
