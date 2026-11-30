# Experimentos (RF17)

Rótulo: TPK. Teste por encontro, o mesmo split do relatório de métricas.

## Curva de aprendizado

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 rows | boosting_calibrated | 1000 | 0.913 | 0.799 | 0.106 | 0.330 | 0.131 |
| 1000 rows | logistic | 1000 | 0.907 | 0.790 | 0.108 | 0.340 | 0.132 |
| 5000 rows | boosting_calibrated | 5000 | 0.925 | 0.830 | 0.098 | 0.307 | 0.110 |
| 5000 rows | logistic | 5000 | 0.914 | 0.807 | 0.104 | 0.325 | 0.132 |
| 10000 rows | boosting_calibrated | 10000 | 0.930 | 0.841 | 0.094 | 0.296 | 0.106 |
| 10000 rows | logistic | 10000 | 0.916 | 0.811 | 0.103 | 0.322 | 0.129 |
| 25000 rows | boosting_calibrated | 25000 | 0.931 | 0.845 | 0.093 | 0.292 | 0.103 |
| 25000 rows | logistic | 25000 | 0.916 | 0.811 | 0.103 | 0.322 | 0.127 |
| 40000 rows | boosting_calibrated | 40000 | 0.933 | 0.848 | 0.092 | 0.290 | 0.100 |
| 40000 rows | logistic | 40000 | 0.916 | 0.811 | 0.103 | 0.321 | 0.126 |

## Ablação de features

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| only_rulebook_ratio | boosting_calibrated | 40000 | 0.792 | 0.540 | 0.158 | 0.473 | 0.246 |
| only_rulebook_ratio | logistic | 40000 | 0.792 | 0.548 | 0.159 | 0.474 | 0.247 |
| ratio_hit_points_defense | boosting_calibrated | 40000 | 0.868 | 0.720 | 0.128 | 0.393 | 0.176 |
| ratio_hit_points_defense | logistic | 40000 | 0.861 | 0.701 | 0.132 | 0.405 | 0.192 |
| ratio_hit_points_defense_damage | boosting_calibrated | 40000 | 0.910 | 0.798 | 0.107 | 0.331 | 0.148 |
| ratio_hit_points_defense_damage | logistic | 40000 | 0.893 | 0.765 | 0.115 | 0.363 | 0.163 |
| only_raw_party_threat_stats | boosting_calibrated | 40000 | 0.906 | 0.802 | 0.108 | 0.337 | 0.132 |
| only_raw_party_threat_stats | logistic | 40000 | 0.876 | 0.736 | 0.124 | 0.387 | 0.168 |
| without_rounds_to_drop | boosting_calibrated | 40000 | 0.929 | 0.840 | 0.095 | 0.298 | 0.111 |
| without_rounds_to_drop | logistic | 40000 | 0.907 | 0.793 | 0.107 | 0.341 | 0.139 |
| all_features | boosting_calibrated | 40000 | 0.933 | 0.848 | 0.092 | 0.290 | 0.100 |
| all_features | logistic | 40000 | 0.916 | 0.811 | 0.103 | 0.321 | 0.126 |

## Estabilidade entre sementes

| modelo | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- |
| boosting_calibrated | 0.933 ± 0.001 | 0.849 ± 0.001 | 0.092 ± 0.001 | 0.288 ± 0.001 | 0.099 ± 0.001 |
| logistic | 0.918 ± 0.001 | 0.814 ± 0.003 | 0.102 ± 0.001 | 0.319 ± 0.002 | 0.127 ± 0.000 |

- semente 0: rounds_for_threats_to_drop_party, challenge_value_max, rounds_for_party_to_drop_threats, nex_mean, challenge_to_nex_ratio
- semente 1: rounds_for_threats_to_drop_party, challenge_value_max, rounds_for_party_to_drop_threats, nex_mean, challenge_to_nex_ratio
- semente 2: rounds_for_threats_to_drop_party, challenge_value_max, rounds_for_party_to_drop_threats, nex_mean, challenge_to_nex_ratio

Correlação de Spearman média entre as ordens SHAP: 0.983
