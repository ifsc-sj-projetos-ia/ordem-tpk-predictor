# Experimentos (RF17)

Rótulo: TPK. Teste por encontro, o mesmo split do relatório de métricas.

## Curva de aprendizado

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 rows | boosting_calibrated | 1000 | 0.913 | 0.791 | 0.103 | 0.322 | 0.116 |
| 1000 rows | logistic | 1000 | 0.897 | 0.768 | 0.108 | 0.345 | 0.135 |
| 5000 rows | boosting_calibrated | 5000 | 0.928 | 0.823 | 0.093 | 0.292 | 0.099 |
| 5000 rows | logistic | 5000 | 0.918 | 0.796 | 0.099 | 0.313 | 0.119 |
| 10000 rows | boosting_calibrated | 10000 | 0.931 | 0.834 | 0.091 | 0.285 | 0.088 |
| 10000 rows | logistic | 10000 | 0.920 | 0.798 | 0.098 | 0.309 | 0.116 |
| 25000 rows | boosting_calibrated | 25000 | 0.934 | 0.841 | 0.089 | 0.278 | 0.085 |
| 25000 rows | logistic | 25000 | 0.920 | 0.803 | 0.097 | 0.308 | 0.114 |
| 40000 rows | boosting_calibrated | 40000 | 0.936 | 0.846 | 0.087 | 0.274 | 0.078 |
| 40000 rows | logistic | 40000 | 0.920 | 0.803 | 0.097 | 0.308 | 0.115 |

## Ablação de features

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| only_rulebook_ratio | boosting_calibrated | 40000 | 0.788 | 0.498 | 0.154 | 0.461 | 0.240 |
| only_rulebook_ratio | logistic | 40000 | 0.787 | 0.501 | 0.154 | 0.464 | 0.240 |
| ratio_hit_points_defense | boosting_calibrated | 40000 | 0.876 | 0.713 | 0.120 | 0.373 | 0.156 |
| ratio_hit_points_defense | logistic | 40000 | 0.863 | 0.679 | 0.126 | 0.393 | 0.172 |
| ratio_hit_points_defense_damage | boosting_calibrated | 40000 | 0.909 | 0.781 | 0.104 | 0.324 | 0.123 |
| ratio_hit_points_defense_damage | logistic | 40000 | 0.890 | 0.741 | 0.113 | 0.358 | 0.148 |
| only_raw_party_threat_stats | boosting_calibrated | 40000 | 0.911 | 0.796 | 0.101 | 0.319 | 0.111 |
| only_raw_party_threat_stats | logistic | 40000 | 0.874 | 0.705 | 0.120 | 0.381 | 0.157 |
| without_rounds_to_drop | boosting_calibrated | 40000 | 0.931 | 0.832 | 0.091 | 0.286 | 0.083 |
| without_rounds_to_drop | logistic | 40000 | 0.911 | 0.781 | 0.102 | 0.326 | 0.123 |
| without_mechanics | boosting_calibrated | 40000 | 0.927 | 0.824 | 0.093 | 0.292 | 0.094 |
| without_mechanics | logistic | 40000 | 0.911 | 0.782 | 0.103 | 0.323 | 0.125 |
| all_features | boosting_calibrated | 40000 | 0.936 | 0.846 | 0.087 | 0.274 | 0.078 |
| all_features | logistic | 40000 | 0.920 | 0.803 | 0.097 | 0.308 | 0.115 |

## Estabilidade entre sementes

| modelo | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- |
| boosting_calibrated | 0.939 ± 0.003 | 0.851 ± 0.005 | 0.085 ± 0.002 | 0.269 ± 0.005 | 0.078 ± 0.000 |
| logistic | 0.924 ± 0.003 | 0.813 ± 0.007 | 0.095 ± 0.002 | 0.302 ± 0.004 | 0.115 ± 0.000 |

- semente 0: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, party_trail_damage_per_round_min, party_tactics
- semente 1: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, party_trail_damage_per_round_min, threat_defense_max
- semente 2: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, threat_defense_max, party_trail_damage_per_round_min

Correlação de Spearman média entre as ordens SHAP: 0.987
