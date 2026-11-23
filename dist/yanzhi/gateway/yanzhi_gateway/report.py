"""Self-contained HTML report: the user-facing deliverable.

Every number in the page comes from a gateway envelope, so the page shows the
same provenance the assistant saw. No external CSS, fonts or JS.
"""

from __future__ import annotations

import argparse
import html
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from .crosscheck import FIN_INDICATORS, FIN_ORDER
from .utils import resolve_symbol, sanitize_error

STYLE = """
:root {
  --bg: #f6f6f3; --card: #ffffff; --ink: #141b18;
  --muted: #56605a; --line: #dedfd8; --accent: #0f766e;
  --up: #b33127; --down: #17683a;
  --warn-bg: #fdf4e3; --warn-line: #dcbb78;
  --bad-bg: #fbeceb; --bad-line: #dfa9a3;
  --ok-bg: #eaf5f1; --ok-line: #a9d6c9;
  --demo-bg: #fdeceb; --demo-line: #d94f45;
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--bg); color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB",
    "Microsoft YaHei", "Segoe UI", sans-serif;
  line-height: 1.65; -webkit-font-smoothing: antialiased;
}
main { max-width: 980px; margin: 0 auto; padding: 36px 24px 64px; }
.eyebrow { font-size: 12px; letter-spacing: .14em; text-transform: uppercase; color: var(--accent); font-weight: 700; }
h1 { font-size: 38px; line-height: 1.15; margin: 10px 0 4px; letter-spacing: -.02em; }
h2 { font-size: 18px; margin: 40px 0 10px; letter-spacing: -.01em; }
.code { color: var(--muted); font-size: 17px; font-variant-numeric: tabular-nums; }
.price-row { display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap; margin-top: 6px; }
.price { font-size: 34px; font-weight: 700; font-variant-numeric: tabular-nums; }
.price small { font-size: 14px; color: var(--muted); font-weight: 500; margin-left: 4px; }
.chg { font-size: 18px; font-weight: 600; font-variant-numeric: tabular-nums; }
.up { color: var(--up); } .down { color: var(--down); } .flat { color: var(--muted); }
.asof { color: var(--muted); font-size: 14px; }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 26px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
.card .k { font-size: 12px; color: var(--muted); }
.card .v { font-size: 15px; font-weight: 600; margin-top: 2px; word-break: break-all; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12.5px; }
.banner { margin: 18px 0; padding: 12px 16px; border-radius: 10px; font-size: 14px; border: 1px solid; }
.banner.warn { background: var(--warn-bg); border-color: var(--warn-line); }
.banner.bad { background: var(--bad-bg); border-color: var(--bad-line); }
.banner.demo { background: var(--demo-bg); border-color: var(--demo-line); font-weight: 700; }
.section-status { color: var(--muted); font-size: 13px; margin: -4px 0 10px; }
.scroll { overflow-x: auto; border: 1px solid var(--line); border-radius: 12px; background: var(--card); }
.scroll:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.scroll-hint { display: none; }
table { width: 100%; border-collapse: collapse; background: var(--card); }
caption { text-align: left; color: var(--muted); font-size: 12px; padding: 10px 14px; }
th, td { padding: 10px 14px; text-align: left; font-size: 14px; border-bottom: 1px solid var(--line); }
th { background: #fafaf7; color: var(--muted); font-weight: 600; font-size: 12px; }
tr:last-child td, tr:last-child th { border-bottom: none; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.kv { display: grid; grid-template-columns: 160px 1fr; gap: 8px 16px; background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 16px; font-size: 14px; }
.kv dt { color: var(--muted); } .kv dd { margin: 0; font-weight: 600; }
.pill { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; border: 1px solid; }
.pill.ok { background: var(--ok-bg); border-color: var(--ok-line); color: #12594a; }
.pill.partial { background: var(--warn-bg); border-color: var(--warn-line); color: #7c5200; }
.pill.conflict { background: var(--bad-bg); border-color: var(--bad-line); color: #8f2419; }
.pill.muted { background: #eef0eb; border-color: var(--line); color: #4d5751; }
.note { color: var(--muted); font-size: 13px; margin-top: 8px; }
details { margin-top: 10px; font-size: 13px; color: var(--muted); }
summary { cursor: pointer; color: var(--accent); }
footer { margin-top: 48px; padding-top: 20px; border-top: 1px solid var(--line); color: var(--muted); font-size: 13px; }
@media (max-width: 720px) {
  h1 { font-size: 28px; } .grid { grid-template-columns: 1fr; }
  .kv { grid-template-columns: 1fr; } main { padding: 24px 16px 48px; }
  .scroll { position: relative; }
  .scroll-hint { display: block; font-size: 12px; color: var(--muted); margin: 0 0 4px; }
  .scroll table th:first-child { position: sticky; left: 0; background: var(--card); z-index: 1; }
  .scroll table thead th:first-child { background: #fafaf7; }
}
@media print {
  body { background: #fff; } main { max-width: none; padding: 0; }
  .scroll { overflow: visible; border: none; } .scroll::after { display: none; }
  .card, table, .kv { break-inside: avoid; }
  h2 { break-after: avoid; } footer { margin-top: 24px; }
}
"""

STATUS_LABEL = {
    "ok": "已比较项一致",
    "partial": "部分字段已核对",
    "conflict": "数据源存在分歧",
    "time_mismatch": "两源时点不一致",
    "as_of_mismatch": "数据日期不一致",
    "unavailable": "未完成交叉校验",
    "no_overlap": "无共同可比值",
}

QUOTE_LABELS = {
    "price": "最新价",
    "prev_close": "昨收",
    "open": "今开",
    "high": "最高",
    "low": "最低",
    "volume": "成交量",
    "amount": "成交额",
    "turnover_rate": "换手率",
    "pe_dynamic": "市盈率(动)",
    "pb": "市净率",
    "total_mv": "总市值",
    "circ_mv": "流通市值",
}


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def fmt_price(value: Any) -> str:
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return "—"


def fmt_money(value: Any) -> str:
    if value is None:
        return "—"
    try:
        f = float(value)
    except (TypeError, ValueError):
        return esc(value)
    if abs(f) >= 1e8:
        return f"{f / 1e8:,.2f} 亿元"
    if abs(f) >= 1e4:
        return f"{f / 1e4:,.2f} 万元"
    return f"{f:,.2f} 元"


def fmt_pct(value: Any) -> str:
    if value is None:
        return "—"
    try:
        f = float(value)
    except (TypeError, ValueError):
        return esc(value)
    if abs(f) < 0.005:
        f = 0.0
    sign = "+" if f > 0 else ""
    return f"{sign}{f:.2f}%"


def fmt_period(value: str) -> str:
    text = str(value)
    if len(text) == 8 and text.isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:]}"
    return text


def fmt_time(value: str | None) -> str:
    text = str(value or "").strip()
    if not text:
        return "—"
    if "T" in text:
        date, _, rest = text.partition("T")
        clock = rest.split("+")[0].split("-0")[0][:8]
        return f"{date} {clock}（北京时间）"
    return fmt_period(text)


def time_tag(value: str | None, label: str) -> str:
    return f'<time datetime="{esc(value)}">{esc(fmt_time(value))}</time>'


def fmt_fin(key: str, value: Any, unit: str | None = None) -> str:
    meta = FIN_INDICATORS.get(key, {})
    unit = unit or meta.get("unit", "")
    if value is None:
        return "—"
    try:
        f = float(value)
    except (TypeError, ValueError):
        return esc(value)
    if unit == "%":
        return f"{f:.2f}%"
    if unit == "元/股":
        return f"{f:.2f}"
    return fmt_money(f)


def pill(status: str) -> str:
    cls = status if status in {"ok", "partial", "conflict"} else "muted"
    return f'<span class="pill {cls}">{esc(STATUS_LABEL.get(status, status))}</span>'


def cross_note(cross: dict[str, Any]) -> str:
    status = cross.get("status", "unavailable")
    checked = len(cross.get("checked") or [])
    missing = len(cross.get("missing") or [])
    skipped = len(cross.get("skipped") or [])
    if status == "ok":
        return f"{checked} 项在容差内一致"
    if status == "partial":
        return f"{checked} 项一致；{missing + skipped} 项未覆盖或口径不同"
    if status == "conflict":
        return f"{len(cross.get('conflicts') or [])} 项超出容差"
    if status == "time_mismatch":
        return esc(cross.get("reason") or "两源时点不一致，未比较")
    if status == "as_of_mismatch":
        return esc(cross.get("reason") or "两源日期不同，未比较")
    return esc(str(cross.get("reason") or "未配置第二源"))


def build_snapshot(symbol: str, run_id: str = "") -> dict[str, Any]:
    """Call the gateway exactly like the assistant would, then package the run."""
    from . import server  # imported late so --adapter can set env first

    sec = resolve_symbol(symbol)
    if not run_id:
        run_id = server.reset_run_manifest()["run_id"]
    quote = server.get_quote(sec.canonical, run_id=run_id)
    profile = server.get_profile(sec.canonical, run_id=run_id)
    financials = server.get_financials(sec.canonical, 4, run_id=run_id)
    manifest = server.get_run_manifest(expected_run_id=run_id, symbol=sec.canonical)
    return {
        "symbol": sec.code,
        "security": sec.canonical,
        "quote": quote,
        "profile": profile,
        "financials": financials,
        "manifest": manifest,
    }


def section_state(name: str, section: dict[str, Any]) -> str:
    """ok | empty | failed — a successful call with nothing to show is not 'complete'."""
    if "error" in section:
        return "failed"
    data = section.get("data") or {}
    if name == "quote":
        ok = data.get("price") is not None
    elif name == "profile":
        ok = any(data.get(key) for key in ("name", "industry", "full_name"))
    else:
        ok = any(
            value is not None
            for item in (data.get("indicators") or {}).values()
            for value in (item.get("values") or {}).values()
        )
    return "ok" if ok else "empty"


def report_state(snapshot: dict[str, Any]) -> str:
    states = [
        section_state(name, snapshot.get(name, {}))
        for name in ("quote", "profile", "financials")
    ]
    if all(state == "ok" for state in states):
        degraded = any(
            (snapshot.get(name, {}).get("provenance") or {}).get("degraded")
            or (snapshot.get(name, {}).get("provenance") or {}).get("cache_state") == "stale"
            for name in ("quote", "profile", "financials")
        )
        return "partial" if degraded else "complete"
    if all(state != "ok" for state in states):
        return "failed"
    return "partial"


def sources_of(snapshot: dict[str, Any]) -> list[str]:
    result = []
    for name in ("quote", "profile", "financials"):
        section = snapshot.get(name, {})
        if "error" not in section:
            result.append(section.get("provenance", {}).get("source", ""))
    return result


def render_report(snapshot: dict[str, Any]) -> str:
    state = report_state(snapshot)
    if state == "failed":
        return _failure_page(snapshot)

    quote = snapshot["quote"]
    profile = snapshot["profile"]
    financials = snapshot["financials"]
    manifest = snapshot.get("manifest", {})
    demo = "fixture" in sources_of(snapshot)

    q_state = section_state("quote", quote)
    p_state = section_state("profile", profile)
    f_state = section_state("financials", financials)
    q_ok, p_ok, f_ok = q_state == "ok", p_state == "ok", f_state == "ok"

    qd = quote.get("data", {}) if q_ok else {}
    qp = quote.get("provenance", {}) if q_ok else {}
    pd = profile.get("data", {}) if p_ok else {}
    pp = profile.get("provenance", {}) if p_ok else {}
    fd = financials.get("data", {}) if f_ok else {}
    fp = financials.get("provenance", {}) if f_ok else {}

    name = qd.get("name") or pd.get("name") or snapshot["symbol"]
    change = qd.get("change_pct")
    change_cls = "up" if isinstance(change, (int, float)) and change > 0 else (
        "down" if isinstance(change, (int, float)) and change < 0 else "flat"
    )
    price_kind = qd.get("price_kind")
    price_label = "演示参考价" if demo else ("收盘价" if price_kind == "close" else "最新价")

    demo_banner = (
        '<div class="banner demo">演示数据 · 非真实行情 · 仅用于功能展示，请勿据此交易或转发为市场报价。</div>'
        if demo
        else ""
    )
    warn_banners = []
    for label, prov in (("行情", qp), ("公司信息", pp), ("财报", fp)):
        if prov.get("degraded"):
            warn_banners.append(
                f'<div class="banner warn"><strong>{esc(label)}：</strong>{esc(short_reason(prov))}'
                f'<details><summary>技术详情</summary>{esc(prov.get("degraded_reason"))}</details></div>'
            )

    quote_html = _quote_table(qd, qp, price_label, qp.get("cross_check") or {}) if q_ok else ""
    profile_html = _profile_block(pd, pp, p_state, profile.get("error"))
    fin_html = _financials_block(fd, fp, f_state, financials.get("error"))

    cross_html = _cross_block(qp.get("cross_check") or {}, "行情", qp)
    cross_html += _cross_block(fp.get("cross_check") or {}, "财报", fp)

    manifest_ok = bool(manifest.get("consistent", True)) and not manifest.get("empty", False)
    data_digest = str(manifest.get("data_digest", ""))[:12] if manifest_ok else "不可用"
    evidence_digest = str(manifest.get("evidence_digest", ""))[:12] if manifest_ok else "不可用"
    run_id = manifest.get("run_id", "")
    complete = "是" if state == "complete" else "否"
    manifest_banner = (
        ""
        if manifest_ok
        else '<div class="banner bad">复现信息不可用：本次运行的调用清单为空或不属于当前运行。</div>'
    )

    title_prefix = "【演示】" if demo else ""
    quote_error = _section_message(q_state, quote.get("error")) if not q_ok else ""
    price_display = (
        f'{fmt_price(qd.get("price"))}<small>元 · {esc(price_label)}</small>'
        if q_ok
        else '<small>行情本次未取得</small>'
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title_prefix}{esc(name)}（{esc(snapshot["symbol"])}）公司速览 · 研值</title>
<style>{STYLE}</style>
</head>
<body>
<main>
  {demo_banner}
  <div class="eyebrow">YANZHI · A 股公司速览{" · 演示" if demo else ""}</div>
  <h1>{title_prefix}{esc(name)} <span class="code">{esc(snapshot["symbol"])}</span></h1>
  <div class="price-row">
    <span class="price">{price_display}</span>
    <span class="chg {change_cls}">{fmt_pct(change)}</span>
    {_price_badge(qp, demo)}
    <span class="asof">{time_tag(qp.get("as_of"), "数据时间")}{" · 来源 " + esc(qp.get("source")) if q_ok else ""}</span>
  </div>
  {"".join(warn_banners)}

  <div class="grid">
    <div class="card"><div class="k">行情校验</div><div class="v">{pill((qp.get("cross_check") or {}).get("status", "unavailable"))}</div><div class="note">{cross_note(qp.get("cross_check") or {})}</div></div>
    <div class="card"><div class="k">财报校验</div><div class="v">{pill((fp.get("cross_check") or {}).get("status", "unavailable"))}</div><div class="note">{cross_note(fp.get("cross_check") or {})}</div></div>
    <div class="card"><div class="k">本次运行</div><div class="v mono">{esc(run_id)}</div><div class="note">数据摘要 {esc(data_digest)} · 证据摘要 {esc(evidence_digest)}</div></div>
  </div>
  <p class="note">校验卡只反映供应商字段在所列口径与期间下的比对范围，不代表审计意见或原始披露已被核验。</p>
  {manifest_banner}

  {cross_html}

  <h2>行情</h2>
  <p class="section-status">{_section_status(qp, q_state, quote.get("error"))}</p>
  {quote_error}
  {quote_html}

  <h2>公司信息</h2>
  <p class="section-status">{_section_status(pp, p_state, profile.get("error"))}</p>
  {profile_html}

  <h2>最近财报</h2>
  <p class="section-status">{_section_status(fp, f_state, financials.get("error"))}</p>
  {fin_html}

  <h2>数据出处</h2>
  <div class="scroll" tabindex="0" role="region" aria-label="数据出处明细">
  <table>
    <caption>本次运行的全部工具调用。内容哈希用于数据比对，不含抓取时刻与缓存状态。</caption>
    <thead><tr><th scope="col">工具</th><th scope="col">来源</th><th scope="col">数据时间</th><th scope="col">缓存</th><th scope="col">内容哈希</th></tr></thead>
    <tbody>{_provenance_rows(manifest)}</tbody>
  </table>
  </div>
  <p class="note">数据摘要（data_digest）只覆盖数据、来源与数据时间：同样的数据与参数，反序或缓存冷热都应得到同一值。
  证据摘要（evidence_digest）追溯本次取数与字段比对记录：核对范围、冲突值、次源及时点、降级与过期状态。
  它**不是审计意见，也不是跨时间稳定的标识**；跨运行比较请用 data_digest。
  本次运行是否完整：{esc(complete)}（失败 {esc(manifest.get("failures", 0))} 次）。模型回答不在摘要范围内。</p>

  <footer>
    {"本页使用本地演示数据。" if demo else "数据来自公开接口，可能存在延迟、口径差异或缺失；交叉校验与降级状态已如实展示。"}
    数据使用受各源许可约束；转发请保留演示/降级/分歧/未核对标记，并逐源确认再分发授权。
    本页由研值 YanZhi 生成于 {esc(datetime.now().strftime("%Y-%m-%d %H:%M"))}。
    <strong>以上为数据整理，不构成投资建议。</strong>
  </footer>
</main>
</body>
</html>
"""


def short_reason(prov: dict[str, Any]) -> str:
    reason = str(prov.get("degraded_reason") or "")
    if "primary source failed" in reason:
        return f"主源不可用，本页采用 {prov.get('source')} 数据"
    if "实时源失败" in reason:
        return "实时源失败，使用过期缓存"
    return reason if len(reason) <= 80 else reason[:80] + "…"


def _price_badge(prov: dict[str, Any], demo: bool) -> str:
    if demo:
        return '<span class="pill muted">演示</span>'
    cross = prov.get("cross_check") or {}
    conflicts = [item.get("field") for item in cross.get("conflicts") or []]
    if "price" in conflicts:
        return '<span class="pill conflict">价格有差异</span>'
    if "price" in (cross.get("checked") or []):
        if cross.get("time_note"):
            return '<span class="pill muted">价格已核对（时点未知）</span>'
        return '<span class="pill ok">价格已核对</span>'
    return '<span class="pill muted">价格未核对</span>'


def _section_message(state: str, error: str | None) -> str:
    if state == "failed":
        return f'<div class="banner bad">本次未取得：{esc(error or "未知错误")}</div>'
    if state == "empty":
        return '<p class="note">数据源返回成功，但没有可展示的内容。</p>'
    return ""


def _section_status(prov: dict[str, Any], state: str, error: str | None) -> str:
    if state == "failed":
        return f"本次未取得：{esc(error or '未知错误')}"
    if state == "empty":
        return "数据源未返回可展示内容"
    if prov.get("source") == "fixture":
        return f"来源 本地演示数据 · 数据时间 {esc(fmt_time(prov.get('as_of')))} · 非真实行情"
    state_name = prov.get("cache_state", "miss")
    cache_text = {
        "miss": "实时抓取",
        "hit": "本地缓存",
        "stale": f"过期缓存（{int(prov.get('stale_age_s', 0))} 秒前）",
    }.get(state_name, state_name)
    return (
        f"来源 {esc(prov.get('source'))} · 数据时间 {esc(fmt_time(prov.get('as_of')))} · "
        f"{esc(cache_text)}"
    )


def _quote_table(
    qd: dict[str, Any], qp: dict[str, Any], price_label: str, cross: dict[str, Any]
) -> str:
    rows = [
        (price_label, f"{fmt_price(qd.get('price'))} 元"),
        ("涨跌幅", fmt_pct(qd.get("change_pct"))),
        ("今开", f"{fmt_price(qd.get('open'))} 元"),
        ("最高", f"{fmt_price(qd.get('high'))} 元"),
        ("最低", f"{fmt_price(qd.get('low'))} 元"),
        ("昨收", f"{fmt_price(qd.get('prev_close'))} 元"),
        ("成交额", fmt_money(qd.get("amount"))),
        ("换手率", "—" if qd.get("turnover_rate") is None else f"{float(qd['turnover_rate']):.2f}%"),
        (
            "市盈率("
            + {"ttm": "TTM", "dynamic": "动"}.get(qd.get("pe_kind"), "口径待确认")
            + ")",
            "—"
            if (qd.get("pe_ttm") or qd.get("pe_dynamic") or qd.get("pe_unverified")) is None
            else f"{float(qd.get('pe_ttm') or qd.get('pe_dynamic') or qd.get('pe_unverified')):.2f} 倍",
        ),
        ("市净率", "—" if qd.get("pb") is None else f"{float(qd['pb']):.2f} 倍"),
        ("总市值", fmt_money(qd.get("total_mv"))),
        ("流通市值", fmt_money(qd.get("circ_mv"))),
    ]
    body = "".join(
        f'<tr><th scope="row">{esc(label)}</th><td class="num">{value}</td>'
        f'<td>{esc(qp.get("source"))}</td><td>{esc(fmt_time(qp.get("as_of")))}</td></tr>'
        for label, value in rows
    )
    displayed = {
        "price", "change_pct", "open", "high", "low", "prev_close",
        "amount", "turnover_rate", "pe_dynamic", "pb", "total_mv", "circ_mv",
    }
    checked = len(set(cross.get("checked") or []) & displayed)
    outside = max(0, len(set(cross.get("checked") or [])) - checked)
    caption = (
        f"行情快照。本页展示 {len(displayed)} 项，其中 {checked} 项参与双源核对；"
        + (f"另有 {outside} 个核对项未在表内展示；" if outside else "")
        + "价格单位：元，金额按亿/万换算。"
    )
    return (
        '<p class="scroll-hint">窄屏可左右滑动查看全部列</p>'
        '<div class="scroll" tabindex="0" role="region" aria-label="行情明细">'
        f'<table><caption>{esc(caption)}</caption>'
        '<thead><tr><th scope="col">指标</th><th scope="col" class="num">数值</th>'
        '<th scope="col">来源</th><th scope="col">数据时间</th></tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
    )


def _profile_block(pd: dict[str, Any], pp: dict[str, Any], state: str, error: str | None) -> str:
    if state == "failed":
        return f'<div class="banner bad">本次未能获取公司信息：{esc(error)}</div>'
    if state == "empty":
        return '<p class="note">数据源未返回可展示的公司信息。</p>'
    rows = [
        ("公司全称", pd.get("full_name") or "未提供"),
        ("行业", pd.get("industry") or "未提供"),
        ("上市时间", fmt_period(pd.get("list_date") or "") or "未提供"),
        ("总股本", "未提供" if pd.get("total_shares") is None else f"{float(pd['total_shares']) / 1e8:,.2f} 亿股"),
        ("流通股本", "未提供" if pd.get("float_shares") is None else f"{float(pd['float_shares']) / 1e8:,.2f} 亿股"),
        ("官网", pd.get("website") or "未提供"),
    ]
    body = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in rows)
    return f'<dl class="kv">{body}</dl>'


def _financials_block(fd: dict[str, Any], fp: dict[str, Any], state: str, error: str | None) -> str:
    if state == "failed":
        return f'<div class="banner bad">本次未能获取财报：{esc(error)}</div>'
    if state == "empty":
        return '<p class="note">数据源返回成功，但没有可展示的财报指标。</p>'
    periods = fd.get("periods", [])
    indicators = fd.get("indicators", {})
    if not periods or not indicators:
        return '<p class="note">数据源未返回可展示的财报指标。</p>'

    ordered = [key for key in FIN_ORDER if key in indicators]
    ordered += [key for key in indicators if key not in ordered]
    head = "".join(f'<th scope="col" class="num">{esc(fmt_period(p))}</th>' for p in periods)
    body_rows = []
    for key in ordered:
        item = indicators[key]
        values = item.get("values", {})
        unit = item.get("unit", "")
        unit_text = "元，按亿/万换算" if unit == "元" else unit
        label = f"{item.get('label', key)}（{unit_text}）"
        cells = "".join(
            f'<td class="num">{fmt_fin(key, values.get(p), item.get("unit"))}</td>'
            for p in periods
        )
        body_rows.append(f'<tr><th scope="row">{esc(label)}</th>{cells}</tr>')
    scope = (fp.get("fields") or {}).get("reporting_scope", "以源站为准")
    version_conflicts = fd.get("version_conflicts") or (fp.get("fields") or {}).get(
        "version_conflicts"
    ) or []
    conflict_banner = (
        '<div class="banner bad"><strong>版本冲突未裁决：</strong>'
        + esc("、".join(fmt_period(p) for p in version_conflicts))
        + " 存在多条不同数值的同期记录；受影响字段："
        + esc(
            "、".join(
                fd.get("version_conflict_fields")
                or (fp.get("fields") or {}).get("version_conflict_fields")
                or ["营业总收入", "归母净利润", "EPS/ROE 等"]
            )
        )
        + "；依赖这些期的同比与单季不应直接采用。</div>"
        if version_conflicts
        else ""
    )
    cross = fp.get("cross_check") or {}
    cells_total = len(ordered) * len(periods)
    cells_checked = len(
        [
            item
            for item in cross.get("checked") or []
            if "@" in str(item)
            and str(item).split("@")[0] in ordered
            and str(item).split("@")[1] in periods
        ]
    )
    cells_outside = max(
        0,
        len([item for item in cross.get("checked") or [] if "@" in str(item)])
        - cells_checked,
    )
    caption = (
        f"列头为报告期末（{'、'.join(fmt_period(p) for p in periods)}）。"
        f"收入、利润与 EPS 为累计口径；资产负债率与每股净资产为期末值。{scope}。"
        f"展示 {len(ordered)} 个指标 × {len(periods)} 期 = {cells_total} 格，其中 {cells_checked} 格参与双源核对"
        + (f"；另有 {cells_outside} 个核对项未在表内展示" if cells_outside else "")
        + "。"
    )
    return (
        conflict_banner
        + '<p class="scroll-hint">窄屏可左右滑动查看全部列</p>'
        + '<div class="scroll" tabindex="0" role="region" aria-label="财报明细">'
        f'<table><caption>{esc(caption)}</caption>'
        f'<thead><tr><th scope="col">指标</th>{head}</tr></thead>'
        f"<tbody>{''.join(body_rows)}</tbody></table></div>"
        '<p class="note">金额按元/万/亿换算；EPS 与每股净资产为元/股；比率为百分数。'
        '不同供应商的口径若不一致，不会计入“两源一致”。</p>'
        + _field_mapping(indicators)
    )


def _field_mapping(indicators: dict[str, Any]) -> str:
    rows = [
        f"{esc(item.get('label', key))} ← {esc(item.get('source_column', '—'))}"
        f"（{esc(item.get('definition', '—'))}）"
        for key, item in indicators.items()
        if item.get("source_column")
    ]
    if not rows:
        return ""
    return "<details><summary>字段映射与口径</summary>" + "<br>".join(rows) + "</details>"


def _cross_block(cross: dict[str, Any], label: str, prov: dict[str, Any]) -> str:
    if not cross:
        return ""
    status = cross.get("status", "unavailable")
    secondary = cross.get("secondary_source")
    conflict_html = ""
    if status == "conflict":
        rows = []
        for item in cross.get("conflicts") or []:
            field = item.get("field", "")
            name = item.get("label") or QUOTE_LABELS.get(str(field).split("@")[0], field)
            period = item.get("period") or (str(field).split("@")[1] if "@" in str(field) else "—")
            unit = item.get("unit") or ""
            rows.append(
                f'<tr><th scope="row">{esc(name)}{"（" + esc(unit) + "）" if unit else ""}</th>'
                f'<td>{esc(fmt_period(period))}</td>'
                f'<td class="num">{esc(item.get("primary"))}</td>'
                f'<td class="num">{esc(item.get("secondary"))}</td>'
                f'<td class="num">{esc(item.get("diff_pct"))}%</td>'
                f'<td class="num">{esc(item.get("tolerance_pct"))}%</td></tr>'
            )
        primary_label = f"{prov.get('source', '主源')} · {fmt_time(prov.get('as_of'))}"
        secondary_label = f"{secondary or '次级源'} · {fmt_time(cross.get('secondary_as_of'))}"
        conflict_html = (
            f'<div class="banner bad"><strong>{esc(label)}存在分歧：</strong>'
            f"{esc(secondary or '次级源')} 与主源不一致，请以交易所披露为准。</div>"
            '<div class="scroll" tabindex="0" role="region" aria-label="分歧明细">'
            f'<table><caption>主源 {esc(primary_label)}；次源 {esc(secondary_label)}。差异为相对差。</caption>'
            '<thead><tr><th scope="col">指标</th><th scope="col">期间</th>'
            '<th scope="col" class="num">主源</th><th scope="col" class="num">次级源</th>'
            '<th scope="col" class="num">差异</th><th scope="col" class="num">容差</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
        )

    detail = []
    if cross.get("checked"):
        detail.append("已核对：" + "、".join(_readable_field(x) for x in cross["checked"]))
    if cross.get("missing"):
        detail.append("未覆盖：" + "、".join(_readable_field(x) for x in cross["missing"]))
    for item in cross.get("skipped") or []:
        if isinstance(item, dict):
            detail.append(
                f"口径不同未比较：{_readable_indicator(item.get('indicator', ''))}"
            )
    if cross.get("time_note"):
        detail.append(str(cross["time_note"]))
    detail_html = (
        "<details><summary>核对明细</summary>" + "<br>".join(esc(x) for x in detail) + "</details>"
        if detail
        else ""
    )
    return (
        f'<p class="section-status"><strong>{esc(label)}校验：</strong>{pill(status)} '
        f"{cross_note(cross)}"
        f'{(" · 次级源 " + esc(secondary)) if secondary else ""}'
        f'{(" · 次源时间 " + esc(fmt_time(cross.get("secondary_as_of")))) if cross.get("secondary_as_of") else ""}'
        f"</p>{conflict_html}{detail_html}"
    )


def _readable_field(field: str) -> str:
    key = str(field).split("@")[0]
    if key in FIN_INDICATORS:
        return FIN_INDICATORS[key]["label"] + (
            "（" + fmt_period(str(field).split("@")[1]) + "）" if "@" in str(field) else ""
        )
    return QUOTE_LABELS.get(key, key)


def _readable_indicator(key: str) -> str:
    return FIN_INDICATORS.get(key, {}).get("label", key)


def _provenance_rows(manifest: dict[str, Any]) -> str:
    rows = []
    for entry in manifest.get("entries", []):
        if entry.get("status") == "error":
            rows.append(
                f'<tr><th scope="row">{esc(entry.get("tool"))}</th><td colspan="4">'
                f'失败（{esc(entry.get("error_code"))}）</td></tr>'
            )
            continue
        rows.append(
            f'<tr><th scope="row">{esc(entry.get("tool"))}</th>'
            f'<td>{esc(entry.get("source"))}</td>'
            f'<td>{esc(fmt_time(entry.get("as_of")))}</td>'
            f'<td>{esc(entry.get("cache_state"))}</td>'
            f'<td class="mono">{esc(str(entry.get("content_hash", ""))[:12])}</td></tr>'
        )
    return "".join(rows) or '<tr><td colspan="5">无调用记录</td></tr>'


def _failure_page(snapshot: dict[str, Any]) -> str:
    modules = []
    for label, name in (("行情", "quote"), ("公司信息", "profile"), ("财报", "financials")):
        section = snapshot.get(name, {})
        if "error" in section:
            modules.append(
                f'<div class="banner bad"><strong>{esc(label)}：</strong>{esc(section.get("error"))}</div>'
            )
    manifest = snapshot.get("manifest", {})
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>【诊断页】{esc(snapshot.get("security", snapshot.get("symbol")))} 数据获取失败 · 研值</title>
<style>{STYLE}</style></head><body><main>
<div class="eyebrow">YANZHI · 诊断页</div>
<h1>{esc(snapshot.get("security", snapshot.get("symbol")))} 本次数据获取失败</h1>
<p class="note">生成时间 {esc(datetime.now().strftime("%Y-%m-%d %H:%M"))}。没有任何数字被记忆补全。</p>
{"".join(modules)}
<p class="note">建议稍后重试；若东财限流，通常 5 分钟后恢复。运行 ID：{esc(manifest.get("run_id", ""))}</p>
</main></body></html>"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a YanZhi HTML report")
    parser.add_argument("--symbol", required=True, help="A-share code, e.g. 600519")
    parser.add_argument("--out", help="output path (default: reports/<code>-<time>.html)")
    parser.add_argument(
        "--adapter",
        choices=["auto", "akshare", "tencent", "sina", "tushare", "fixture"],
        help="override YANZHI_ADAPTER for this run",
    )
    args = parser.parse_args(argv)

    if args.adapter:
        os.environ["YANZHI_ADAPTER"] = args.adapter

    try:
        sec = resolve_symbol(args.symbol)
    except Exception as exc:
        print(f"error: {sanitize_error(exc)}")
        return 2

    try:
        snapshot = build_snapshot(sec.canonical)
        page = render_report(snapshot)
        state = report_state(snapshot)
        demo = "fixture" in sources_of(snapshot)
        out = Path(args.out) if args.out else (
            Path("reports")
            / f"{sec.code}-{'demo-' if demo else ''}{datetime.now():%Y%m%d-%H%M}.html"
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page, encoding="utf-8")
    except Exception as exc:
        print("status: failed")
        print(f"error: {sanitize_error(exc)}")
        return 2

    manifest = snapshot.get("manifest", {})
    print(f"status: {state}" + (" (demo)" if demo else ""))
    print(f"report: {out.resolve()}")
    print(f"data_digest: {str(manifest.get('data_digest', ''))[:12]}")
    print(f"evidence_digest: {str(manifest.get('evidence_digest', ''))[:12]}")
    print(f"run_id: {manifest.get('run_id', '')}")
    return {"complete": 0, "partial": 1, "failed": 2}[state]


if __name__ == "__main__":
    raise SystemExit(main())
