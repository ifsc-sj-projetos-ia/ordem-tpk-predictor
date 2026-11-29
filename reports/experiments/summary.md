# Experimentos (RF17)

Rótulo: TPK. Teste por encontro, o mesmo split do relatório de métricas.

## Curva de aprendizado

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 rows | boosting_calibrated | 1000 | 0.960 | 0.936 | 0.078 | 0.322 | 0.072 |
| 1000 rows | logistic | 1000 | 0.965 | 0.953 | 0.074 | 0.237 | 0.065 |
| 5000 rows | boosting_calibrated | 5000 | 0.965 | 0.947 | 0.074 | 0.252 | 0.063 |
| 5000 rows | logistic | 5000 | 0.965 | 0.954 | 0.073 | 0.236 | 0.062 |
| 10000 rows | boosting_calibrated | 10000 | 0.966 | 0.951 | 0.072 | 0.237 | 0.059 |
| 10000 rows | logistic | 10000 | 0.966 | 0.955 | 0.072 | 0.233 | 0.060 |
| 25000 rows | boosting_calibrated | 25000 | 0.967 | 0.954 | 0.071 | 0.231 | 0.055 |
| 25000 rows | logistic | 25000 | 0.966 | 0.955 | 0.072 | 0.232 | 0.061 |
| 39999 rows | boosting_calibrated | 39999 | 0.967 | 0.955 | 0.071 | 0.228 | 0.054 |
| 39999 rows | logistic | 39999 | 0.966 | 0.955 | 0.072 | 0.232 | 0.060 |

## Ablação de features

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| only_rulebook_ratio | boosting_calibrated | 39999 | 0.780 | 0.649 | 0.181 | 0.531 | 0.290 |
| only_rulebook_ratio | logistic | 39999 | 0.773 | 0.644 | 0.206 | 0.600 | 0.338 |
| ratio_hit_points_defense | boosting_calibrated | 39999 | 0.937 | 0.913 | 0.099 | 0.314 | 0.132 |
| ratio_hit_points_defense | logistic | 39999 | 0.930 | 0.905 | 0.105 | 0.334 | 0.154 |
| ratio_hit_points_defense_damage | boosting_calibrated | 39999 | 0.964 | 0.951 | 0.074 | 0.237 | 0.064 |
| ratio_hit_points_defense_damage | logistic | 39999 | 0.959 | 0.946 | 0.078 | 0.255 | 0.081 |
| only_raw_party_threat_stats | boosting_calibrated | 39999 | 0.952 | 0.934 | 0.086 | 0.273 | 0.097 |
| only_raw_party_threat_stats | logistic | 39999 | 0.941 | 0.920 | 0.096 | 0.307 | 0.130 |
| without_rounds_to_drop | boosting_calibrated | 39999 | 0.966 | 0.953 | 0.072 | 0.233 | 0.055 |
| without_rounds_to_drop | logistic | 39999 | 0.963 | 0.951 | 0.074 | 0.243 | 0.071 |
| all_features | boosting_calibrated | 39999 | 0.967 | 0.955 | 0.071 | 0.228 | 0.054 |
| all_features | logistic | 39999 | 0.966 | 0.955 | 0.072 | 0.232 | 0.060 |

## Estabilidade entre sementes

| modelo | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- |
| boosting_calibrated | 0.968 ± 0.000 | 0.954 ± 0.000 | 0.071 ± 0.001 | 0.227 ± 0.001 | 0.054 ± 0.001 |
| logistic | 0.966 ± 0.001 | 0.955 ± 0.000 | 0.072 ± 0.001 | 0.231 ± 0.002 | 0.060 ± 0.000 |

- semente 0: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, threat_defense_mean, party_damage_per_round
- semente 1: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, threat_defense_mean, party_damage_per_round
- semente 2: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, threat_defense_mean, party_damage_per_round

Correlação de Spearman média entre as ordens SHAP: 0.965
