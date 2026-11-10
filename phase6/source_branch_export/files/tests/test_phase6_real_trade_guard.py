"""P6-D5 真实交易技术阻断：隔离测试（不联网、不读任何密钥、不触碰正式系统）。"""
from __future__ import annotations

import inspect
import json
import subprocess
import sys
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from live import real_trade_guard as G  # noqa: E402

ALL_MET = {n: {"status": "满足", "evidence": f"fake/{n}.md", "recorded_by": "test"} for n in G.CONDITIONS}


@pytest.mark.parametrize("action", sorted(G.REAL_MONEY_ACTIONS) + ["something_new"])
def test_default_deny_every_action(action):
    with pytest.raises(G.RealTradingBlocked):
        G.assert_real_trading_allowed(action)


@pytest.mark.parametrize("action", sorted(G.REAL_MONEY_ACTIONS))
def test_deny_even_when_all_four_conditions_recorded_met(action):
    gate = G.LiveGateStatus.from_dict(ALL_MET)
    ev = gate.evaluate()
    assert ev["all_four_recorded_met"] is True and ev["allowed"] is False
    with pytest.raises(G.RealTradingBlocked):
        G.assert_real_trading_allowed(action, gate=gate, force=True, override=True, approved=True)


def test_four_conditions_recorded_separately_and_evidence_required():
    ev = G.LiveGateStatus.from_dict({}).evaluate()
    assert list(ev["conditions"]) == list(G.CONDITIONS) and ev["unmet"] == list(G.CONDITIONS)
    partial = dict(ALL_MET)
    partial["user_explicit_approval"] = {"status": "满足", "evidence": None}  # 没有证据不算满足
    ev2 = G.LiveGateStatus.from_dict(partial).evaluate()
    assert ev2["unmet"] == ["user_explicit_approval"] and ev2["allowed"] is False


def test_no_allow_code_path_in_module():
    """结构性检查：唯一入口函数体内没有 return 语句（只能 raise）。"""
    src = inspect.getsource(G.assert_real_trading_allowed)
    assert "return" not in src and "raise RealTradingBlocked" in src


def test_committed_condition_status_file_all_unmet():
    p = ROOT / "reports" / "phase6" / "live_gate_conditions.json"
    d = json.loads(p.read_text())
    ev = G.LiveGateStatus.from_dict(d["conditions"]).evaluate()
    assert ev["unmet"] == list(G.CONDITIONS)


BLOCKED = [
    ("POST", "https://api.binance.com/api/v3/order", None, None),
    ("DELETE", "https://api.binance.com/api/v3/order", None, None),
    ("GET", "https://api.binance.com/api/v3/account", None, None),
    ("GET", "https://api.binance.com/sapi/v1/capital/withdraw/history", None, None),
    ("POST", "https://api.binance.com/sapi/v1/asset/transfer", None, None),
    ("GET", "https://api.binance.com/api/v3/klines", {"X-MBX-APIKEY": "redacted"}, None),
    ("GET", "https://api.binance.com/api/v3/klines?symbol=BTCUSDT&signature=abc", None, None),
    ("POST", "https://www.okx.com/api/v5/trade/order", None, None),
    ("GET", "https://www.okx.com/api/v5/account/balance", None, None),
    ("GET", "https://www.okx.com/api/v5/asset/balances", {"OK-ACCESS-KEY": "redacted"}, None),
    ("GET", "https://fapi.binance.com/fapi/v1/order", None, None),
    ("GET", "https://api.binance.com/api/v3/userDataStream", None, None),
    ("GET", "https://api.binance.com/unknown/path", None, None),
]
ALLOWED = [
    ("GET", "https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1d"),
    ("GET", "https://www.okx.com/api/v5/market/history-candles?instId=BTC-USDT"),
    ("GET", "https://www.okx.com/api/v5/public/funding-rate-history?instId=BTC-USDT-SWAP"),
    ("GET", "https://fapi.binance.com/fapi/v1/fundingRate?symbol=BTCUSDT"),
    ("GET", "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-2024-01.zip"),
    ("GET", "https://query1.finance.yahoo.com/v8/finance/chart/SPY"),
    ("POST", "https://example.org/not-an-exchange"),
]


@pytest.mark.parametrize("method,url,headers,params", BLOCKED)
def test_http_check_blocks(method, url, headers, params):
    with pytest.raises(G.RealTradingBlocked):
        G.check_http_request(method, url, headers=headers, params=params)


@pytest.mark.parametrize("method,url", ALLOWED)
def test_http_check_allows_public_market_data(method, url):
    G.check_http_request(method, url)


@pytest.fixture
def stub_transport(monkeypatch):
    calls = []

    def fake(self, method, url, *a, **k):  # noqa: ANN001
        calls.append((method, url))
        r = requests.Response(); r.status_code = 200; r._content = b"{}"
        return r

    monkeypatch.setattr(requests.Session, "request", fake)
    yield calls
    G.uninstall_http_guard()


def test_installed_guard_blocks_before_transport(stub_transport):
    G.install_http_guard()
    with pytest.raises(G.RealTradingBlocked):
        requests.post("https://api.binance.com/api/v3/order", data={"symbol": "BTCUSDT"})
    with pytest.raises(G.RealTradingBlocked):
        requests.get("https://www.okx.com/api/v5/account/balance")
    assert stub_transport == [], "被拒绝的请求不得到达传输层"
    requests.get("https://api.binance.com/api/v3/klines", params={"symbol": "BTCUSDT", "interval": "1d"})
    assert len(stub_transport) == 1


def test_counterproof_without_guard_request_reaches_transport(stub_transport):
    """反证：不安装阻断时，同一下单请求会到达传输层 —— 证明上一个测试确实是阻断在起作用。"""
    G.uninstall_http_guard()
    requests.post("https://api.binance.com/api/v3/order", data={"symbol": "BTCUSDT"})
    assert stub_transport and stub_transport[0][0].upper() == "POST"


def test_env_secret_names_detected_without_reading_values():
    env = {"PATH": "/usr/bin", "BINANCE_API_SECRET": "THIS-VALUE-MUST-NOT-APPEAR", "OKX_PASSPHRASE": "x", "HOME": "/home/box"}
    names = G.check_env_for_secrets(env)
    assert names == ["BINANCE_API_SECRET", "OKX_PASSPHRASE"]
    with pytest.raises(G.RealTradingBlocked) as ei:
        G.assert_no_exchange_secrets_in_env(env)
    assert "THIS-VALUE-MUST-NOT-APPEAR" not in str(ei.value)


def test_current_process_env_has_no_exchange_secret_names():
    assert G.check_env_for_secrets() == []


def test_static_scan_repo_has_no_trading_endpoints():
    files = [str(p) for d in ("src", "scripts") for p in (ROOT / d).rglob("*.py") if "live/real_trade_guard.py" not in str(p)]
    assert files
    assert G.static_scan(files) == []


def test_static_scan_detects_planted_trading_code(tmp_path):
    p = tmp_path / "bad.py"
    p.write_text('URL = "https://api.binance.com/api/v3/order"\nsig = hmac.new(secret.encode(), q, sha256)\n')
    hits = G.static_scan([str(p)])
    assert {h["path"] for h in hits} == {"/api/v3/order", "hmac-with-secret"}


def test_limitation_guard_is_in_process_only():
    """如实记录局限：不导入本模块（例如 python -S 或其他解释器）的进程不受阻断。本测试断言该局限存在。"""
    out = subprocess.run([sys.executable, "-S", "-c", "import sys; print('live.real_trade_guard' in sys.modules)"],
                         capture_output=True, text=True, timeout=30)
    assert out.stdout.strip() == "False"
