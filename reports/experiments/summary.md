# Experimentos (RF17)

Rótulo: TPK. Teste por encontro, o mesmo split do relatório de métricas.

## Curva de aprendizado

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 rows | boosting_calibrated | 1000 | 0.912 | 0.793 | 0.102 | 0.319 | 0.119 |
| 1000 rows | logistic | 1000 | 0.906 | 0.784 | 0.104 | 0.335 | 0.127 |
| 5000 rows | boosting_calibrated | 5000 | 0.932 | 0.833 | 0.089 | 0.282 | 0.088 |
| 5000 rows | logistic | 5000 | 0.924 | 0.809 | 0.095 | 0.300 | 0.115 |
| 10000 rows | boosting_calibrated | 10000 | 0.936 | 0.845 | 0.087 | 0.274 | 0.082 |
| 10000 rows | logistic | 10000 | 0.924 | 0.814 | 0.094 | 0.301 | 0.115 |
| 25000 rows | boosting_calibrated | 25000 | 0.939 | 0.851 | 0.085 | 0.269 | 0.080 |
| 25000 rows | logistic | 25000 | 0.925 | 0.815 | 0.094 | 0.299 | 0.116 |
| 40000 rows | boosting_calibrated | 40000 | 0.939 | 0.853 | 0.085 | 0.267 | 0.077 |
| 40000 rows | logistic | 40000 | 0.926 | 0.815 | 0.094 | 0.298 | 0.116 |

## Ablação de features

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| only_rulebook_ratio | boosting_calibrated | 40000 | 0.784 | 0.496 | 0.154 | 0.462 | 0.240 |
| only_rulebook_ratio | logistic | 40000 | 0.784 | 0.498 | 0.155 | 0.464 | 0.241 |
| ratio_hit_points_defense | boosting_calibrated | 40000 | 0.879 | 0.723 | 0.118 | 0.366 | 0.151 |
| ratio_hit_points_defense | logistic | 40000 | 0.867 | 0.694 | 0.123 | 0.384 | 0.168 |
| ratio_hit_points_defense_damage | boosting_calibrated | 40000 | 0.912 | 0.795 | 0.101 | 0.316 | 0.126 |
| ratio_hit_points_defense_damage | logistic | 40000 | 0.895 | 0.759 | 0.109 | 0.347 | 0.146 |
| only_raw_party_threat_stats | boosting_calibrated | 40000 | 0.913 | 0.803 | 0.100 | 0.314 | 0.110 |
| only_raw_party_threat_stats | logistic | 40000 | 0.880 | 0.720 | 0.118 | 0.370 | 0.155 |
| without_rounds_to_drop | boosting_calibrated | 40000 | 0.935 | 0.844 | 0.088 | 0.276 | 0.081 |
| without_rounds_to_drop | logistic | 40000 | 0.917 | 0.797 | 0.098 | 0.313 | 0.122 |
| without_mechanics | boosting_calibrated | 40000 | 0.929 | 0.831 | 0.091 | 0.288 | 0.095 |
| without_mechanics | logistic | 40000 | 0.915 | 0.797 | 0.099 | 0.315 | 0.124 |
| all_features | boosting_calibrated | 40000 | 0.939 | 0.853 | 0.085 | 0.267 | 0.077 |
| all_features | logistic | 40000 | 0.926 | 0.815 | 0.094 | 0.298 | 0.116 |

## Estabilidade entre sementes

| modelo | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- |
| boosting_calibrated | 0.940 ± 0.001 | 0.853 ± 0.001 | 0.084 ± 0.001 | 0.266 ± 0.001 | 0.076 ± 0.000 |
| logistic | 0.925 ± 0.001 | 0.815 ± 0.003 | 0.094 ± 0.001 | 0.298 ± 0.003 | 0.115 ± 0.000 |

- semente 0: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, threat_defense_max, party_trail_damage_per_round_min
- semente 1: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, party_trail_damage_per_round_min, threat_defense_max
- semente 2: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, threat_defense_max, party_trail_damage_per_round_min

Correlação de Spearman média entre as ordens SHAP: 0.989
