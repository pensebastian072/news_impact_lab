"""Keyword topics for headlines.

Written before any return was looked at (see PREREG.md). The first rule that
matches wins, in the order below. The rules are crude on purpose: every
assignment can be read and checked by hand.
"""
from __future__ import annotations

import re

RULES: list[tuple[str, str]] = [
    ("fed_rates",
     r"\b(fed|fed's|fomc|federal reserve|powell|rate cuts?|rate hikes?|rate decision|"
     r"interest rates?|central banks?|ecb|boj|bank of england|bank of japan|lagarde|"
     r"quantitative (easing|tightening)|balance sheet|dot plot|beige book|jackson hole|"
     r"treasury yields?|bond yields?|10-year yield)\b"),
    ("macro_data",
     r"\b(cpi|ppi|pce|inflation|consumer prices?|producer prices?|nonfarm|non-farm|"
     r"payrolls?|jobs report|unemployment|jobless claims|gdp|retail sales|ism|pmi|"
     r"consumer sentiment|consumer confidence|housing starts|home sales|durable goods|"
     r"jolts|adp|industrial production|factory orders|trade balance|recession)\b"),
    ("tariffs_trade",
     r"\b(tariffs?|trade deal|trade war|trade talks|trade agreement|trade truce|"
     r"export controls?|export ban|export curbs?|import dut(y|ies)|reciprocal|usmca|wto)\b"),
    ("geopolitics",
     r"\b(war|missiles?|air ?strikes?|iran|iranian|israel|israeli|russia|russian|"
     r"ukraine|ukrainian|hormuz|ceasefire|invasion|invades?|nuclear|taiwan|north korea|"
     r"hamas|hezbollah|houthis?|red sea|military|troops|sanctions?|gaza|putin|zelensky|"
     r"nato|drone attack|attacks?|attacked)\b"),
    ("energy",
     r"\b(opec|crude|oil|brent|wti|barrels?|eia|inventor(y|ies)|natural gas|gasoline|"
     r"refiner(y|ies)|pipeline|saudi|strategic petroleum reserve|rig count)\b"),
    ("metals",
     r"\b(gold|silver|copper|bullion|precious metals?|platinum|palladium|lme|comex)\b"),
    ("crypto",
     r"\b(bitcoin|btc|crypto|cryptocurrency|cryptocurrencies|ethereum|ether|eth|"
     r"stablecoins?|binance|coinbase|blockchain|tokens?|altcoins?|dogecoin|solana|xrp|"
     r"ripple|defi|nft|halving|microstrategy|tether|ftx|satoshi|memecoins?)\b"),
    ("covid",
     r"\b(covid|covid-19|coronavirus|vaccines?|pandemic|lockdowns?|omicron|variant)\b"),
    ("politics_fiscal",
     r"\b(shutdown|debt ceiling|debt limit|congress|senate|house passes|house votes|"
     r"stimulus|white house|trump|biden|harris|election|treasury|yellen|bessent|budget|"
     r"tax|taxes|executive order|supreme court|sec|gensler|regulators?|regulation)\b"),
    ("corporate",
     r"\b(earnings|eps|revenue|guidance|q[1-4]|quarterly|upgrades?|upgraded|downgrades?|"
     r"downgraded|price target|analysts?|shares|ipo|buyback|dividend|merger|acquisition|"
     r"acquires?|ceo|nvidia|apple|tesla|microsoft|amazon|meta|alphabet|google|openai)\b"),
]

# Headlines that describe the price itself. These are written because the
# market moved, so the move is the cause and the headline is the effect.
REACTIVE = (
    r"\b(trading (higher|lower)|moving (higher|lower)|movers?|why (is|are)|"
    r"what's going on|here's why|market on close|imbalance|rall(y|ies|ied|ying)|"
    r"sell-?off|plung(e|es|ed|ing)|surg(e|es|ed|ing)|soar(s|ed|ing)?|"
    r"tumbl(e|es|ed|ing)|slump(s|ed|ing)?|spik(e|es|ed|ing)|record high|all-time high|"
    r"hits? (a )?(new |fresh )?(high|low)|jumps?|jumped|sinks?|sank|slides?|slid|"
    r"drops?|dropped|falls?|fell|rises?|rose|gains?|gained|climbs?|climbed|dips?|dipped|"
    r"mid-day|market wrap|market update|market summary|market clock|pre-market|"
    r"premarket|after-hours|futures (rise|fall|point|higher|lower|flat|mixed|slip|edge))\b"
    r"|\b(up|down) \d+(\.\d+)?%"
)

_COMPILED = [(name, re.compile(pat, re.IGNORECASE)) for name, pat in RULES]
_REACTIVE = re.compile(REACTIVE, re.IGNORECASE)

TOPIC_ORDER = [name for name, _ in RULES] + ["market_wrap", "other"]


def classify(headline: str) -> tuple[str, bool]:
    """Return (topic, describes_price) for one headline."""
    text = headline or ""
    reactive = bool(_REACTIVE.search(text))
    for name, rx in _COMPILED:
        if rx.search(text):
            return name, reactive
    return ("market_wrap" if reactive else "other"), reactive
