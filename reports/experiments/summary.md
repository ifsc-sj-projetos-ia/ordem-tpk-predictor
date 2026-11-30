# Experimentos (RF17)

Rótulo: TPK. Teste por encontro, o mesmo split do relatório de métricas.

## Curva de aprendizado

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 rows | boosting_calibrated | 1000 | 0.948 | 0.955 | 0.091 | 0.292 | 0.088 |
| 1000 rows | logistic | 1000 | 0.951 | 0.957 | 0.088 | 0.286 | 0.089 |
| 5000 rows | boosting_calibrated | 5000 | 0.954 | 0.961 | 0.085 | 0.274 | 0.070 |
| 5000 rows | logistic | 5000 | 0.952 | 0.959 | 0.086 | 0.280 | 0.076 |
| 10000 rows | boosting_calibrated | 10000 | 0.957 | 0.964 | 0.082 | 0.265 | 0.071 |
| 10000 rows | logistic | 10000 | 0.952 | 0.959 | 0.086 | 0.279 | 0.072 |
| 25000 rows | boosting_calibrated | 25000 | 0.959 | 0.965 | 0.081 | 0.260 | 0.067 |
| 25000 rows | logistic | 25000 | 0.953 | 0.959 | 0.086 | 0.278 | 0.073 |
| 39999 rows | boosting_calibrated | 39999 | 0.959 | 0.966 | 0.080 | 0.258 | 0.067 |
| 39999 rows | logistic | 39999 | 0.953 | 0.959 | 0.086 | 0.278 | 0.074 |

## Ablação de features

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| only_rulebook_ratio | boosting_calibrated | 39999 | 0.831 | 0.824 | 0.165 | 0.495 | 0.261 |
| only_rulebook_ratio | logistic | 39999 | 0.828 | 0.832 | 0.167 | 0.504 | 0.263 |
| ratio_hit_points_defense | boosting_calibrated | 39999 | 0.911 | 0.925 | 0.120 | 0.375 | 0.157 |
| ratio_hit_points_defense | logistic | 39999 | 0.906 | 0.919 | 0.124 | 0.386 | 0.167 |
| ratio_hit_points_defense_damage | boosting_calibrated | 39999 | 0.950 | 0.957 | 0.089 | 0.285 | 0.083 |
| ratio_hit_points_defense_damage | logistic | 39999 | 0.942 | 0.949 | 0.095 | 0.312 | 0.096 |
| only_raw_party_threat_stats | boosting_calibrated | 39999 | 0.933 | 0.945 | 0.103 | 0.326 | 0.107 |
| only_raw_party_threat_stats | logistic | 39999 | 0.915 | 0.928 | 0.118 | 0.368 | 0.137 |
| without_rounds_to_drop | boosting_calibrated | 39999 | 0.956 | 0.964 | 0.083 | 0.267 | 0.068 |
| without_rounds_to_drop | logistic | 39999 | 0.947 | 0.954 | 0.091 | 0.297 | 0.083 |
| all_features | boosting_calibrated | 39999 | 0.959 | 0.966 | 0.080 | 0.258 | 0.067 |
| all_features | logistic | 39999 | 0.953 | 0.959 | 0.086 | 0.278 | 0.074 |

## Estabilidade entre sementes

| modelo | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- |
| boosting_calibrated | 0.960 ± 0.001 | 0.966 ± 0.001 | 0.079 ± 0.001 | 0.255 ± 0.003 | 0.067 ± 0.000 |
| logistic | 0.953 ± 0.000 | 0.958 ± 0.001 | 0.085 ± 0.001 | 0.277 ± 0.001 | 0.074 ± 0.000 |

- semente 0: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, party_damage_per_round, challenge_to_nex_ratio
- semente 1: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, party_damage_per_round, challenge_to_nex_ratio
- semente 2: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, challenge_to_nex_ratio, party_damage_per_round

Correlação de Spearman média entre as ordens SHAP: 0.986
