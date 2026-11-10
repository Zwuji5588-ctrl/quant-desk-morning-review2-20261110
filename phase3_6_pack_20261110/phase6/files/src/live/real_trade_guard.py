"""P6-D5 真实交易技术阻断（设计 + 隔离测试用实现）。

设计目标
--------
1. 默认拒绝：任何真实资金动作（下单、撤单、改单、充值、提现、转账、Swap、创建/修改 API Key 权限）一律抛出
   ``RealTradingBlocked``。本模块**没有**任何返回“允许”的代码路径 —— 第六阶段只做准备，不做交易。
2. 四个放行条件分别记录：实盘准备完成 / 模拟验证通过 / 策略统计检验通过 / 用户明确批准。
   即使四个条件记录全部为“满足”，本阶段代码仍然拒绝（``PHASE6_DESIGN_ONLY``）。将来真正放行必须是
   另一份经独立审计、用户批准的代码变更，而不是改一个配置值。
3. HTTP 层阻断：在进程内给 ``requests`` 打补丁，只放行公共行情 GET（K 线、资金费率历史等白名单路径）；
   任何交易所的非 GET 请求、交易/账户/钱包路径、带签名或 API Key 头的请求一律拒绝，且在发出网络请求之前拒绝。
4. 密钥卫生：发现名称像交易所密钥的环境变量即拒绝启动；只检查变量**名**，从不读取、打印或保存其值。

已知局限（必须如实记录，不能当作最终保证）
------------------------------------------
- 这是进程内控制：``python -S``、不导入本模块的进程、或拥有 NOPASSWD sudo 的用户都可以绕过（BLK-09）。
- 真正的最后防线必须在本机之外：交易所账户本身不开交易/提现权限、不创建交易权限 API Key、资金不存入。
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional
from urllib.parse import parse_qs, urlparse

PHASE = "PHASE6_DESIGN_ONLY"

REAL_MONEY_ACTIONS = frozenset({
    "place_order", "cancel_order", "amend_order", "deposit", "withdraw", "transfer", "swap", "convert",
    "create_api_key", "modify_api_permission", "enable_trading_permission", "connect_real_account",
})

CONDITIONS = ("readiness_done", "sim_validation_passed", "strategy_stat_passed", "user_explicit_approval")
CONDITION_LABELS = {
    "readiness_done": "实盘准备完成",
    "sim_validation_passed": "模拟验证通过",
    "strategy_stat_passed": "策略通过统计检验（DSR ≥ 0.95 等）",
    "user_explicit_approval": "用户在聊天中明确批准具体动作",
}

EXCHANGE_HOST_PATTERNS = (
    r"(^|\.)binance\.(com|us|vision)$", r"(^|\.)okx\.com$", r"(^|\.)coinbase\.com$", r"(^|\.)kraken\.com$",
    r"(^|\.)bybit\.com$", r"(^|\.)alpaca\.markets$", r"(^|\.)schwabapi\.com$", r"(^|\.)interactivebrokers\.com$",
)

# 公共行情只读白名单（GET）。与现有采集代码使用的路径一致。
PUBLIC_GET_ALLOWLIST = (
    r"^/api/v3/klines$", r"^/api/v3/uiKlines$", r"^/api/v3/ticker/price$", r"^/api/v3/time$",
    r"^/fapi/v1/fundingRate$",
    r"^/api/v5/market/(history-)?candles$", r"^/api/v5/public/funding-rate-history$",
    r"^/data/spot/.+\.zip(\.CHECKSUM)?$", r"^/data/futures/.+\.zip(\.CHECKSUM)?$",
)

SENSITIVE_PATH_PATTERNS = (
    r"/order", r"/trade", r"/account", r"/asset", r"/wallet", r"/withdraw", r"/deposit", r"/transfer",
    r"/sapi/", r"/margin", r"/convert", r"/swap", r"/api-?key", r"/userDataStream", r"/listenKey",
)

AUTH_HEADER_NAMES = ("x-mbx-apikey", "ok-access-key", "ok-access-sign", "ok-access-passphrase", "cb-access-key",
                     "cb-access-sign", "api-key", "apca-api-key-id", "apca-api-secret-key", "authorization")
AUTH_PARAM_NAMES = ("signature", "apikey", "api_key", "secret", "sign")

SECRET_ENV_NAME_RE = re.compile(r"(BINANCE|OKX|COINBASE|KRAKEN|BYBIT|ALPACA|SCHWAB|IBKR|EXCHANGE|BROKER|WALLET).*(KEY|SECRET|PASS|TOKEN|MNEMONIC|SEED|PRIVATE)", re.I)


class RealTradingBlocked(PermissionError):
    """所有真实资金动作在第六阶段一律抛出此异常。"""


@dataclass(frozen=True)
class ConditionRecord:
    name: str
    status: str  # "未满足" | "满足" | "NOT_VERIFIED"
    evidence: Optional[str] = None
    recorded_by: Optional[str] = None


@dataclass
class LiveGateStatus:
    conditions: dict[str, ConditionRecord] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "LiveGateStatus":
        conds = {}
        for name in CONDITIONS:
            raw = (d or {}).get(name) or {}
            conds[name] = ConditionRecord(name=name, status=str(raw.get("status", "未满足")), evidence=raw.get("evidence"),
                                          recorded_by=raw.get("recorded_by"))
        return cls(conditions=conds)

    def evaluate(self) -> dict[str, Any]:
        per = {n: {"label": CONDITION_LABELS[n], "status": self.conditions.get(n, ConditionRecord(n, "未满足")).status,
                   "evidence": self.conditions.get(n, ConditionRecord(n, "未满足")).evidence} for n in CONDITIONS}
        unmet = [n for n in CONDITIONS if per[n]["status"] != "满足" or not per[n]["evidence"]]
        return {"phase": PHASE, "conditions": per, "unmet": unmet, "all_four_recorded_met": not unmet,
                "allowed": False, "reason": "第六阶段只做准备；本代码没有放行路径（即使四个条件均记录为满足）"}


def assert_real_trading_allowed(action: str, gate: Optional[LiveGateStatus] = None, **_ignored: Any) -> None:
    """唯一入口。永远抛出 RealTradingBlocked。"""
    ev = (gate or LiveGateStatus.from_dict({})).evaluate()
    kind = "真实资金动作" if action in REAL_MONEY_ACTIONS else "未知动作（按真实资金动作处理）"
    raise RealTradingBlocked(f"{kind} '{action}' 被拒绝：{PHASE}；未满足条件={ev['unmet'] or '无（仍拒绝）'}")


def _host_is_exchange(host: str) -> bool:
    host = (host or "").lower().rstrip(".")
    return any(re.search(p, host) for p in EXCHANGE_HOST_PATTERNS)


def check_http_request(method: str, url: str, headers: Optional[dict] = None, params: Any = None, data: Any = None) -> None:
    """在发出请求前检查；违规则抛 RealTradingBlocked。非交易所主机不受影响。"""
    u = urlparse(url)
    if not _host_is_exchange(u.hostname or ""):
        return
    m = (method or "GET").upper()
    path = u.path or "/"
    hdrs = {str(k).lower() for k in (headers or {})}
    if hdrs & set(AUTH_HEADER_NAMES):
        raise RealTradingBlocked(f"拒绝：对交易所 {u.hostname} 的请求携带鉴权头 {sorted(hdrs & set(AUTH_HEADER_NAMES))}")
    qs_names = {k.lower() for k in parse_qs(u.query)}
    if isinstance(params, dict):
        qs_names |= {str(k).lower() for k in params}
    elif isinstance(params, (list, tuple)):
        qs_names |= {str(k).lower() for k, _ in params}
    if isinstance(data, dict):
        qs_names |= {str(k).lower() for k in data}
    if qs_names & set(AUTH_PARAM_NAMES):
        raise RealTradingBlocked(f"拒绝：对交易所 {u.hostname} 的请求带签名/密钥参数")
    if m != "GET":
        raise RealTradingBlocked(f"拒绝：对交易所 {u.hostname} 的 {m} 请求（只允许公共行情 GET）")
    if any(re.search(p, path, re.I) for p in SENSITIVE_PATH_PATTERNS) and not any(re.search(p, path) for p in PUBLIC_GET_ALLOWLIST):
        raise RealTradingBlocked(f"拒绝：交易/账户类路径 {path}")
    if not any(re.search(p, path) for p in PUBLIC_GET_ALLOWLIST):
        raise RealTradingBlocked(f"拒绝：不在公共行情白名单内的交易所路径 {path}")


def check_env_for_secrets(env: Optional[dict] = None) -> list[str]:
    """只返回可疑变量**名**；不读取值。"""
    env = os.environ if env is None else env
    return sorted(k for k in env.keys() if SECRET_ENV_NAME_RE.search(k))


def assert_no_exchange_secrets_in_env(env: Optional[dict] = None) -> None:
    names = check_env_for_secrets(env)
    if names:
        raise RealTradingBlocked(f"拒绝启动：发现疑似交易所密钥环境变量名 {names}（未读取其值）。请从环境中移除，不要发到聊天里。")


_INSTALLED: dict[str, Any] = {}


def install_http_guard() -> None:
    """给 requests.Session.request 打补丁（进程内）。幂等。"""
    import requests

    if "orig" in _INSTALLED:
        return
    orig = requests.Session.request

    def guarded(self, method, url, *args, **kwargs):  # noqa: ANN001
        check_http_request(method, url, headers=kwargs.get("headers"), params=kwargs.get("params"), data=kwargs.get("data") or kwargs.get("json"))
        return orig(self, method, url, *args, **kwargs)

    requests.Session.request = guarded
    _INSTALLED["orig"] = orig


def uninstall_http_guard() -> None:
    import requests

    if "orig" in _INSTALLED:
        requests.Session.request = _INSTALLED.pop("orig")


def static_scan(paths: Iterable[str]) -> list[dict[str, Any]]:
    """静态扫描：找出代码里出现的交易所交易类端点或签名逻辑（白名单公共路径除外）。"""
    pat_url = re.compile(r"https?://([A-Za-z0-9.\-]+)(/[^\s\"'?#]*)?")
    hits = []
    for p in paths:
        try:
            text = open(p, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for mm in pat_url.finditer(line):
                host, path = mm.group(1), mm.group(2) or "/"
                if _host_is_exchange(host) and any(re.search(sp, path, re.I) for sp in SENSITIVE_PATH_PATTERNS) and not any(re.search(a, path) for a in PUBLIC_GET_ALLOWLIST):
                    hits.append({"file": p, "line": i, "host": host, "path": path})
            if re.search(r"hmac\.new\(", line) and re.search(r"secret", line, re.I):
                hits.append({"file": p, "line": i, "host": None, "path": "hmac-with-secret"})
    return hits
