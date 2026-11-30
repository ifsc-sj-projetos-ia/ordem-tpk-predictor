# Experimentos de generalização

## Sem as features de VD (split do relatório)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_features | logistic | 10000 | 0.920 | 0.097 | 0.307 | 0.116 | 0.044 | 0.119 |
| all_features | random_forest | 10000 | 0.931 | 0.092 | 0.292 | 0.101 | 0.082 | 0.134 |
| all_features | boosting | 10000 | 0.936 | 0.087 | 0.275 | 0.078 | 0.037 | 0.086 |
| without_vd | logistic | 10000 | 0.917 | 0.098 | 0.312 | 0.120 | 0.052 | 0.129 |
| without_vd | random_forest | 10000 | 0.931 | 0.092 | 0.292 | 0.104 | 0.091 | 0.143 |
| without_vd | boosting | 10000 | 0.935 | 0.088 | 0.277 | 0.082 | 0.039 | 0.092 |

## E1a: ameaças fora do treino (só encontros com elas)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_with_them | logistic | 3671 | 0.918 | 0.098 | 0.308 | 0.116 | 0.063 | 0.159 |
| trained_with_them | random_forest | 3671 | 0.923 | 0.096 | 0.304 | 0.102 | 0.133 | 0.150 |
| trained_with_them | boosting | 3671 | 0.932 | 0.089 | 0.282 | 0.079 | 0.066 | 0.106 |
| held_out | logistic | 3671 | 0.916 | 0.099 | 0.311 | 0.116 | 0.056 | 0.154 |
| held_out | random_forest | 3671 | 0.919 | 0.099 | 0.312 | 0.109 | 0.172 | 0.189 |
| held_out | boosting | 3671 | 0.928 | 0.093 | 0.290 | 0.090 | 0.087 | 0.141 |

## E1b: treino com VD máximo <= 80, teste em VD 100-140 e VD alto

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_all_vd | logistic | 2390 | 0.909 | 0.102 | 0.322 |  | 0.044 | 0.119 |
| trained_all_vd | random_forest | 2390 | 0.916 | 0.100 | 0.315 |  | 0.082 | 0.134 |
| trained_all_vd | boosting | 2390 | 0.925 | 0.093 | 0.295 |  | 0.037 | 0.086 |
| trained_vd_le_80 | logistic | 2390 | 0.906 | 0.108 | 0.343 |  | 0.056 | 0.110 |
| trained_vd_le_80 | random_forest | 2390 | 0.909 | 0.105 | 0.329 |  | 0.315 | 0.377 |
| trained_vd_le_80 | boosting | 2390 | 0.917 | 0.098 | 0.310 |  | 0.178 | 0.310 |

## E2: orçamento de simulação equivalente

- mae_mc_1: 0.113
- mae_mc_5: 0.057
- mae_mc_10: 0.037
- mae_mc_30: 0.025
- mae_mc_100: 0.015
- ms_per_simulation: 3.404
- mae_model: 0.078
- ms_per_prediction_with_shap: 5.740

Ameaças fora do treino em E1a: blood_lady, blood_titan, feral_hog, jaguar, kerberos, police_chief.
