"""H4 and H5 from PREREG.md: what the headline text adds, tested walk-forward.

No tuning anywhere: one vectoriser setting, one regularisation strength.
The vectoriser is fitted on the training rows of each block only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from . import config


def _vectoriser() -> TfidfVectorizer:
    return TfidfVectorizer(ngram_range=(1, 2), min_df=5, sublinear_tf=True,
                           lowercase=True, max_features=50000)


def _fit_score(xtr, ytr, xte) -> np.ndarray:
    clf = LogisticRegression(C=1.0, max_iter=2000)
    clf.fit(xtr, ytr)
    return clf.predict_proba(xte)[:, 1]


def _auc(y, score) -> float:
    return float(roc_auc_score(y, score)) if 0 < y.sum() < len(y) else float("nan")


def _top_tenth(y, score) -> float:
    k = max(1, len(y) // 10)
    return float(y[np.argsort(-score)[:k]].mean())


def _blocks(d: pd.DataFrame):
    for start, end in config.TEST_BLOCKS:
        s, e = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
        train = d["ts"] < s - pd.Timedelta(days=config.EMBARGO_DAYS)
        test = (d["ts"] >= s) & (d["ts"] < e)
        yield f"{start[:7]} to {end[:7]}", train.values, test.values


def big_move(ev: pd.DataFrame) -> pd.DataFrame:
    """H4: is a big 15-minute reaction predictable from the headline words?"""
    d = ev[ev["measured"] & ev["z_pre30"].notna()].sort_values("ts").reset_index(drop=True)
    y = (d["z_15"].abs() >= config.BIG_Z).values.astype(int)
    pre = np.clip(d["z_pre30"].abs().values, 0, 10)[:, None]
    rows = []
    for label, tr, te in _blocks(d):
        if tr.sum() < 200 or te.sum() < 50 or y[tr].sum() < 10 or y[te].sum() < 2:
            rows.append({"block": label, "train": int(tr.sum()), "test": int(te.sum()),
                         "note": "too few rows"})
            continue
        vec = _vectoriser()
        xtr = vec.fit_transform(d.loc[tr, "headline"])
        xte = vec.transform(d.loc[te, "headline"])
        sa = _fit_score(pre[tr], y[tr], pre[te])
        sb = _fit_score(xtr, y[tr], xte)
        sc = _fit_score(hstack([xtr, csr_matrix(pre[tr])]).tocsr(), y[tr],
                        hstack([xte, csr_matrix(pre[te])]).tocsr())
        rows.append({
            "block": label, "train": int(tr.sum()), "test": int(te.sum()),
            "test_days": int(d.loc[te, "day"].nunique()),
            "big_share": float(y[te].mean()),
            "auc_A_move_before": _auc(y[te], sa),
            "auc_B_words": _auc(y[te], sb),
            "auc_C_both": _auc(y[te], sc),
            "C_minus_A": _auc(y[te], sc) - _auc(y[te], sa),
            "top_tenth_A": _top_tenth(y[te], sa),
            "top_tenth_B": _top_tenth(y[te], sb),
            "top_tenth_C": _top_tenth(y[te], sc),
            "note": "",
        })
    return pd.DataFrame(rows)


def direction(ev: pd.DataFrame) -> pd.DataFrame:
    """H5: do the headline words say whether the move is up or down?"""
    d = ev[ev["measured"] & ev["z_pre30"].notna()
           & (ev["z_15"].abs() >= config.DIRECTION_MIN_Z)]
    d = d.sort_values("ts").reset_index(drop=True)
    y = (d["z_15"] > 0).values.astype(int)
    rows = []
    for label, tr, te in _blocks(d):
        if tr.sum() < 200 or te.sum() < 50 or len(set(y[tr])) < 2 or len(set(y[te])) < 2:
            rows.append({"block": label, "train": int(tr.sum()), "test": int(te.sum()),
                         "note": "too few rows"})
            continue
        vec = _vectoriser()
        xtr = vec.fit_transform(d.loc[tr, "headline"])
        xte = vec.transform(d.loc[te, "headline"])
        sb = _fit_score(xtr, y[tr], xte)
        rows.append({
            "block": label, "train": int(tr.sum()), "test": int(te.sum()),
            "test_days": int(d.loc[te, "day"].nunique()),
            "up_share": float(y[te].mean()),
            "auc_words": _auc(y[te], sb),
            "auc_move_before_sign": _auc(y[te], d.loc[te, "z_pre30"].values),
            "hit_rate_words": float(((sb > 0.5).astype(int) == y[te]).mean()),
            "note": "",
        })
    return pd.DataFrame(rows)


def words(ev: pd.DataFrame, n: int = 25) -> pd.DataFrame:
    """Words most tied to a big reaction. Fitted on the whole sample: descriptive only."""
    d = ev[ev["measured"]]
    y = (d["z_15"].abs() >= config.BIG_Z).values.astype(int)
    if y.sum() < 10 or len(d) < 200:
        return pd.DataFrame(columns=["side", "phrase", "weight", "headlines"])
    vec = _vectoriser()
    x = vec.fit_transform(d["headline"])
    clf = LogisticRegression(C=1.0, max_iter=2000).fit(x, y)
    names = np.array(vec.get_feature_names_out())
    coef = clf.coef_[0]
    count = np.asarray((x > 0).sum(axis=0)).ravel()
    order = np.argsort(coef)
    rows = [{"side": "more often a big reaction", "phrase": names[i],
             "weight": float(coef[i]), "headlines": int(count[i])} for i in order[::-1][:n]]
    rows += [{"side": "less often a big reaction", "phrase": names[i],
              "weight": float(coef[i]), "headlines": int(count[i])} for i in order[:n]]
    return pd.DataFrame(rows)
