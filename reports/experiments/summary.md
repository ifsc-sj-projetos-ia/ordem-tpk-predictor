# Experimentos (RF17)

Rótulo: TPK. Teste por encontro, o mesmo split do relatório de métricas.

## Curva de aprendizado

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 rows | boosting_calibrated | 1000 | 0.914 | 0.708 | 0.083 | 0.266 | 0.081 |
| 1000 rows | logistic | 1000 | 0.896 | 0.687 | 0.088 | 0.287 | 0.093 |
| 5000 rows | boosting_calibrated | 5000 | 0.926 | 0.753 | 0.077 | 0.246 | 0.068 |
| 5000 rows | logistic | 5000 | 0.906 | 0.704 | 0.084 | 0.280 | 0.088 |
| 10000 rows | boosting_calibrated | 10000 | 0.928 | 0.758 | 0.076 | 0.243 | 0.068 |
| 10000 rows | logistic | 10000 | 0.907 | 0.704 | 0.084 | 0.277 | 0.092 |
| 25000 rows | boosting_calibrated | 25000 | 0.934 | 0.775 | 0.073 | 0.234 | 0.060 |
| 25000 rows | logistic | 25000 | 0.908 | 0.708 | 0.084 | 0.278 | 0.088 |
| 40000 rows | boosting_calibrated | 40000 | 0.936 | 0.780 | 0.072 | 0.231 | 0.058 |
| 40000 rows | logistic | 40000 | 0.909 | 0.709 | 0.083 | 0.277 | 0.087 |

## Ablação de features

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| only_rulebook_ratio | boosting_calibrated | 40000 | 0.764 | 0.350 | 0.125 | 0.390 | 0.189 |
| only_rulebook_ratio | logistic | 40000 | 0.764 | 0.358 | 0.125 | 0.393 | 0.189 |
| ratio_hit_points_defense | boosting_calibrated | 40000 | 0.858 | 0.585 | 0.102 | 0.324 | 0.136 |
| ratio_hit_points_defense | logistic | 40000 | 0.846 | 0.556 | 0.106 | 0.337 | 0.150 |
| ratio_hit_points_defense_damage | boosting_calibrated | 40000 | 0.903 | 0.695 | 0.087 | 0.277 | 0.092 |
| ratio_hit_points_defense_damage | logistic | 40000 | 0.878 | 0.634 | 0.095 | 0.309 | 0.120 |
| only_raw_party_threat_stats | boosting_calibrated | 40000 | 0.901 | 0.694 | 0.086 | 0.279 | 0.094 |
| only_raw_party_threat_stats | logistic | 40000 | 0.863 | 0.597 | 0.100 | 0.323 | 0.127 |
| without_rounds_to_drop | boosting_calibrated | 40000 | 0.932 | 0.769 | 0.074 | 0.238 | 0.065 |
| without_rounds_to_drop | logistic | 40000 | 0.904 | 0.697 | 0.085 | 0.280 | 0.090 |
| without_mechanics | boosting_calibrated | 40000 | 0.926 | 0.749 | 0.077 | 0.247 | 0.070 |
| without_mechanics | logistic | 40000 | 0.898 | 0.681 | 0.088 | 0.291 | 0.099 |
| all_features | boosting_calibrated | 40000 | 0.936 | 0.780 | 0.072 | 0.231 | 0.058 |
| all_features | logistic | 40000 | 0.909 | 0.709 | 0.083 | 0.277 | 0.087 |

## Estabilidade entre sementes

| modelo | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- |
| boosting_calibrated | 0.936 ± 0.002 | 0.779 ± 0.004 | 0.072 ± 0.001 | 0.231 ± 0.003 | 0.058 ± 0.000 |
| logistic | 0.911 ± 0.004 | 0.706 ± 0.012 | 0.084 ± 0.002 | 0.273 ± 0.006 | 0.088 ± 0.001 |

- semente 0: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, threat_damage_per_round, party_hit_points_total
- semente 1: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, threat_defense_max, party_damage_per_round_min
- semente 2: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, party_damage_per_round_min, threat_defense_max

Correlação de Spearman média entre as ordens SHAP: 0.952
