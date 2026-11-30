# Experimentos (RF17)

Rótulo: TPK. Teste por encontro, o mesmo split do relatório de métricas.

## Curva de aprendizado

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 rows | boosting_calibrated | 1000 | 0.918 | 0.804 | 0.104 | 0.324 | 0.122 |
| 1000 rows | logistic | 1000 | 0.919 | 0.822 | 0.101 | 0.319 | 0.128 |
| 5000 rows | boosting_calibrated | 5000 | 0.938 | 0.859 | 0.089 | 0.280 | 0.093 |
| 5000 rows | logistic | 5000 | 0.927 | 0.837 | 0.095 | 0.302 | 0.121 |
| 10000 rows | boosting_calibrated | 10000 | 0.939 | 0.861 | 0.088 | 0.277 | 0.092 |
| 10000 rows | logistic | 10000 | 0.927 | 0.838 | 0.095 | 0.301 | 0.119 |
| 25000 rows | boosting_calibrated | 25000 | 0.942 | 0.868 | 0.086 | 0.271 | 0.089 |
| 25000 rows | logistic | 25000 | 0.928 | 0.839 | 0.095 | 0.299 | 0.118 |
| 40000 rows | boosting_calibrated | 40000 | 0.943 | 0.871 | 0.085 | 0.267 | 0.083 |
| 40000 rows | logistic | 40000 | 0.929 | 0.840 | 0.094 | 0.298 | 0.118 |

## Ablação de features

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| only_rulebook_ratio | boosting_calibrated | 40000 | 0.795 | 0.544 | 0.157 | 0.472 | 0.247 |
| only_rulebook_ratio | logistic | 40000 | 0.795 | 0.548 | 0.157 | 0.473 | 0.247 |
| ratio_hit_points_defense | boosting_calibrated | 40000 | 0.873 | 0.726 | 0.125 | 0.387 | 0.176 |
| ratio_hit_points_defense | logistic | 40000 | 0.867 | 0.713 | 0.129 | 0.398 | 0.192 |
| ratio_hit_points_defense_damage | boosting_calibrated | 40000 | 0.912 | 0.801 | 0.106 | 0.328 | 0.147 |
| ratio_hit_points_defense_damage | logistic | 40000 | 0.895 | 0.775 | 0.113 | 0.359 | 0.163 |
| only_raw_party_threat_stats | boosting_calibrated | 40000 | 0.915 | 0.819 | 0.102 | 0.322 | 0.120 |
| only_raw_party_threat_stats | logistic | 40000 | 0.890 | 0.763 | 0.117 | 0.367 | 0.162 |
| without_rounds_to_drop | boosting_calibrated | 40000 | 0.939 | 0.861 | 0.089 | 0.277 | 0.093 |
| without_rounds_to_drop | logistic | 40000 | 0.920 | 0.827 | 0.098 | 0.315 | 0.131 |
| without_mechanics | boosting_calibrated | 40000 | 0.933 | 0.852 | 0.092 | 0.288 | 0.100 |
| without_mechanics | logistic | 40000 | 0.920 | 0.823 | 0.100 | 0.314 | 0.127 |
| all_features | boosting_calibrated | 40000 | 0.943 | 0.871 | 0.085 | 0.267 | 0.083 |
| all_features | logistic | 40000 | 0.929 | 0.840 | 0.094 | 0.298 | 0.118 |

## Estabilidade entre sementes

| modelo | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- |
| boosting_calibrated | 0.944 ± 0.001 | 0.872 ± 0.002 | 0.084 ± 0.001 | 0.266 ± 0.002 | 0.084 ± 0.001 |
| logistic | 0.928 ± 0.002 | 0.837 ± 0.003 | 0.095 ± 0.001 | 0.300 ± 0.002 | 0.117 ± 0.000 |

- semente 0: rounds_for_threats_to_drop_party, challenge_value_max, rounds_for_party_to_drop_threats, party_trail_damage_per_round, challenge_to_nex_ratio
- semente 1: rounds_for_threats_to_drop_party, challenge_value_max, rounds_for_party_to_drop_threats, party_trail_damage_per_round, challenge_to_nex_ratio
- semente 2: rounds_for_threats_to_drop_party, challenge_value_max, rounds_for_party_to_drop_threats, party_trail_damage_per_round, challenge_to_nex_ratio

Correlação de Spearman média entre as ordens SHAP: 0.990
