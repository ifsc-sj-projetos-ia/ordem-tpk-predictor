# Experimentos (RF17)

Rótulo: TPK. Teste por encontro, o mesmo split do relatório de métricas.

## Curva de aprendizado

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1000 rows | boosting_calibrated | 1000 | 0.961 | 0.935 | 0.077 | 0.297 | 0.071 |
| 1000 rows | logistic | 1000 | 0.968 | 0.954 | 0.069 | 0.224 | 0.055 |
| 5000 rows | boosting_calibrated | 5000 | 0.969 | 0.951 | 0.068 | 0.250 | 0.057 |
| 5000 rows | logistic | 5000 | 0.970 | 0.957 | 0.068 | 0.218 | 0.048 |
| 10000 rows | boosting_calibrated | 10000 | 0.969 | 0.952 | 0.068 | 0.237 | 0.051 |
| 10000 rows | logistic | 10000 | 0.970 | 0.958 | 0.067 | 0.217 | 0.049 |
| 25000 rows | boosting_calibrated | 25000 | 0.971 | 0.956 | 0.066 | 0.217 | 0.049 |
| 25000 rows | logistic | 25000 | 0.970 | 0.958 | 0.067 | 0.217 | 0.049 |
| 40000 rows | boosting_calibrated | 40000 | 0.972 | 0.958 | 0.066 | 0.217 | 0.048 |
| 40000 rows | logistic | 40000 | 0.970 | 0.958 | 0.067 | 0.217 | 0.048 |

## Ablação de features

| variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| only_rulebook_ratio | boosting_calibrated | 40000 | 0.794 | 0.644 | 0.175 | 0.512 | 0.296 |
| only_rulebook_ratio | logistic | 40000 | 0.788 | 0.649 | 0.203 | 0.596 | 0.371 |
| ratio_hit_points_defense | boosting_calibrated | 40000 | 0.933 | 0.897 | 0.103 | 0.325 | 0.132 |
| ratio_hit_points_defense | logistic | 40000 | 0.927 | 0.891 | 0.107 | 0.340 | 0.144 |
| ratio_hit_points_defense_damage | boosting_calibrated | 40000 | 0.967 | 0.951 | 0.071 | 0.227 | 0.065 |
| ratio_hit_points_defense_damage | logistic | 40000 | 0.963 | 0.948 | 0.074 | 0.241 | 0.077 |
| only_raw_party_threat_stats | boosting_calibrated | 40000 | 0.954 | 0.930 | 0.085 | 0.268 | 0.088 |
| only_raw_party_threat_stats | logistic | 40000 | 0.939 | 0.911 | 0.097 | 0.310 | 0.117 |
| without_rounds_to_drop | boosting_calibrated | 40000 | 0.970 | 0.955 | 0.068 | 0.219 | 0.052 |
| without_rounds_to_drop | logistic | 40000 | 0.968 | 0.955 | 0.069 | 0.225 | 0.059 |
| all_features | boosting_calibrated | 40000 | 0.972 | 0.958 | 0.066 | 0.217 | 0.048 |
| all_features | logistic | 40000 | 0.970 | 0.958 | 0.067 | 0.217 | 0.048 |

## Estabilidade entre sementes

| modelo | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
| --- | --- | --- | --- | --- | --- |
| boosting_calibrated | 0.972 ± 0.001 | 0.958 ± 0.001 | 0.066 ± 0.001 | 0.213 ± 0.005 | 0.048 ± 0.000 |
| logistic | 0.970 ± 0.000 | 0.958 ± 0.000 | 0.067 ± 0.000 | 0.216 ± 0.002 | 0.049 ± 0.000 |

- semente 0: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, party_damage_per_round, threat_defense_mean
- semente 1: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, party_damage_per_round, threat_defense_mean
- semente 2: rounds_for_threats_to_drop_party, rounds_for_party_to_drop_threats, challenge_value_max, party_damage_per_round, threat_defense_mean

Correlação de Spearman média entre as ordens SHAP: 0.973
