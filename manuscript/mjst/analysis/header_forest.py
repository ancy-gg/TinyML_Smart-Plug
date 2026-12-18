import re, numpy as np
class HeaderForest:
    """Exact re-implementation of the firmware arc_rf_predict() from a generated header."""
    def __init__(self, path):
        h = open(path, encoding="utf-8").read()
        self.n = len(re.findall(r"static const int16_t tree_\d+_left\[", h))
        def arr(name, dt):
            m = re.search(r"%s\[\d+\] = \{([^}]*)\}" % re.escape(name), h)
            return np.array([x.strip().rstrip('f') for x in m.group(1).split(',')], dtype=np.float64).astype(dt)
        self.trees = []
        for i in range(self.n):
            self.trees.append((arr(f"tree_{i}_left", np.int32), arr(f"tree_{i}_right", np.int32),
                               arr(f"tree_{i}_feature", np.int32), arr(f"tree_{i}_threshold", np.float32),
                               arr(f"tree_{i}_leaf_pos", np.float32)))
        m = re.search(r"arc_family_thresholds\[6\] = \{([^}]*)\}", h)
        self.family_thr = [float(x.strip().rstrip('f')) for x in m.group(1).split(',')]
        g = lambda k: float(re.search(r"#define %s ([0-9.]+)f?" % k, h).group(1))
        self.conf_min = g("ARC_CONTEXT_CONFIDENCE_MIN"); self.thr_unknown = g("ARC_THRESHOLD_UNKNOWN")
        self.feature_order = re.findall(r"^// \[\d+\] (\S+)", h, re.M)
    def predict_proba(self, X):
        X = np.asarray(X, dtype=np.float64).astype(np.float32)
        out = np.zeros(len(X), dtype=np.float32)
        for left, right, feat, thr, leaf in self.trees:
            node = np.zeros(len(X), dtype=np.int32)
            active = left[node] != -1
            while active.any():
                idx = np.where(active)[0]
                nd = node[idx]
                go_left = X[idx, feat[nd]] <= thr[nd]
                node[idx] = np.where(go_left, left[nd], right[nd])
                active = left[node] != -1
            out += leaf[node]
        return out / np.float32(self.n)
