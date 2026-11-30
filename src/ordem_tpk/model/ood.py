"""How far an encounter's feature vector sits from the encounters the model was trained on.

The surrogate only interpolates between simulated combats, so "outside training" means a
feature vector far from every training vector, not a threat the sampler never drew. The score
is the distance to the k-th nearest training vector after standardizing each feature, divided
by a threshold: above 1, the encounter is out of distribution (OOD) and Monte Carlo leads.

The threshold is the ``1 - FLAGGED_SHARE`` quantile of the same distance over the held-out test
encounters, so about 1% of encounters drawn like the training set are flagged. The test side
shares no feature vector with the training side (``splitting``), so those distances are honest;
training vectors measured against themselves would sit closer and flag fewer.

k-NN rather than an isolation forest: a forest's splits stop at the training range, so its
score saturates just past the edge and cannot tell "a little out" from "far out"; the distance
keeps growing with how far the model would extrapolate.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from ordem_tpk.model.columns import feature_matrix

NEIGHBORS = 5
FLAGGED_SHARE = 0.01


@dataclass(frozen=True)
class OodDetector:
    """Standardizer, the training vectors' neighbor index and the flagging distance."""

    scaler: StandardScaler
    neighbors: NearestNeighbors
    threshold: float

    def scores(self, frame: pd.DataFrame) -> npt.NDArray[np.float64]:
        """k-th neighbor distance over the threshold, per row; above 1 is out of distribution.

        ``detector.scores(test).mean() < 1``
        """
        distances = self._kth_distances(frame)
        return distances / self.threshold

    def _kth_distances(self, frame: pd.DataFrame) -> npt.NDArray[np.float64]:
        scaled = self.scaler.transform(feature_matrix(frame))
        distances, _ = self.neighbors.kneighbors(scaled)
        return np.asarray(distances[:, -1], dtype=np.float64)


def fit_ood_detector(
    train: pd.DataFrame, held_out: pd.DataFrame, flagged_share: float = FLAGGED_SHARE
) -> OodDetector:
    """Index the distinct training vectors; set the threshold so ``held_out`` flags ~share.

    ``fit_ood_detector(train, test).scores(test)`` is above 1 on about 1% of ``test``.
    """
    # Repeated vectors (several combats of one encounter) would be their own neighbors.
    distinct = feature_matrix(train).drop_duplicates()
    if len(distinct) < NEIGHBORS:
        raise ValueError(
            f"{len(distinct)} distinct training vectors; expected at least {NEIGHBORS}"
        )
    scaler = StandardScaler().fit(distinct)
    neighbors = NearestNeighbors(n_neighbors=NEIGHBORS).fit(scaler.transform(distinct))
    unfitted = OodDetector(scaler, neighbors, threshold=1.0)
    threshold = float(np.quantile(unfitted._kth_distances(held_out), 1.0 - flagged_share))
    # A held-out set sitting on the training vectors gives 0; any distance is then far.
    return OodDetector(scaler, neighbors, max(threshold, float(np.finfo(np.float64).eps)))
