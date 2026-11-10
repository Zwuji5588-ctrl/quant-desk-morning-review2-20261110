"""整改设计 20261110 —— 第六阶段进程内阻断的绕过路径（只做本地对象/标志检查，不发任何网络请求）。
在第六阶段分支 14b86f6 的 `git archive` 临时副本中运行。"""
from __future__ import annotations

import http.client
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
assert ROOT != Path("/workspace/quant-desk")
sys.path.insert(0, str(ROOT / "src"))
from live import real_trade_guard as G  # noqa: E402
import requests  # noqa: E402

PY = sys.executable


def test_cur_guard_patches_only_requests_session():
    orig_urlopen = urllib.request.urlopen
    orig_https_req = http.client.HTTPSConnection.request
    orig_sess = requests.Session.request
    G.install_http_guard()
    try:
        assert requests.Session.request is not orig_sess                     # requests 被拦截
        assert urllib.request.urlopen is orig_urlopen                        # urllib 未拦截（直接 HTTP 绕过路径）
        assert http.client.HTTPSConnection.request is orig_https_req         # http.client 未拦截
    finally:
        G.uninstall_http_guard()


def test_cur_guard_blocks_exchange_post_before_network():
    try:
        G.check_http_request("POST", "https://api.binance.com/api/v3/order", headers={"X-MBX-APIKEY": "x"})
    except G.RealTradingBlocked:
        pass
    else:
        raise AssertionError("expected block")


def test_cur_separate_process_does_not_inherit_guard():
    code = "import requests,sys; print(requests.Session.request.__qualname__)"
    G.install_http_guard()
    try:
        out = subprocess.run([PY, "-c", code], capture_output=True, text=True).stdout.strip()
    finally:
        G.uninstall_http_guard()
    assert out == "Session.request"                                       # 子进程里是原始 requests（无补丁）


def test_cur_python_dash_S_skips_site_pth():
    with_site = subprocess.run([PY, "-c", "import sys; print(sys.flags.no_site, 'site' in sys.modules)"], capture_output=True, text=True).stdout.split()
    no_site = subprocess.run([PY, "-S", "-c", "import sys; print(sys.flags.no_site, 'site' in sys.modules)"], capture_output=True, text=True).stdout.split()
    assert with_site == ["0", "True"] and no_site == ["1", "False"]       # -S：site-packages 的 .pth（含 qd_ledger_guard.pth）不会执行


def test_cur_guard_has_no_allow_path():
    for a in sorted(G.REAL_MONEY_ACTIONS):
        try:
            G.assert_real_trading_allowed(a)
        except G.RealTradingBlocked:
            continue
        raise AssertionError(a)
