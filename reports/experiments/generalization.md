# Experimentos de generalização

## Sem as features de VD (split do relatório)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_features | logistic | 10000 | 0.916 | 0.103 | 0.322 | 0.127 | 0.052 | 0.106 |
| all_features | random_forest | 10000 | 0.930 | 0.095 | 0.300 | 0.120 | 0.078 | 0.131 |
| all_features | boosting | 10000 | 0.933 | 0.092 | 0.290 | 0.101 | 0.040 | 0.091 |
| without_vd | logistic | 10000 | 0.909 | 0.107 | 0.334 | 0.141 | 0.052 | 0.109 |
| without_vd | random_forest | 10000 | 0.923 | 0.099 | 0.313 | 0.133 | 0.101 | 0.154 |
| without_vd | boosting | 10000 | 0.925 | 0.097 | 0.305 | 0.118 | 0.045 | 0.103 |

## E1a: ameaças fora do treino (só encontros com elas)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_with_them | logistic | 3647 | 0.907 | 0.106 | 0.332 | 0.141 | 0.062 | 0.128 |
| trained_with_them | random_forest | 3647 | 0.921 | 0.099 | 0.313 | 0.131 | 0.121 | 0.150 |
| trained_with_them | boosting | 3647 | 0.925 | 0.096 | 0.300 | 0.107 | 0.070 | 0.103 |
| held_out | logistic | 3647 | 0.906 | 0.107 | 0.334 | 0.143 | 0.060 | 0.130 |
| held_out | random_forest | 3647 | 0.918 | 0.102 | 0.321 | 0.134 | 0.137 | 0.163 |
| held_out | boosting | 3647 | 0.924 | 0.097 | 0.303 | 0.110 | 0.068 | 0.108 |

## E1b: treino com VD máximo <= 80, teste em VD 100-140 e VD alto

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_all_vd | logistic | 2294 | 0.895 | 0.109 | 0.341 |  | 0.052 | 0.106 |
| trained_all_vd | random_forest | 2294 | 0.913 | 0.099 | 0.317 |  | 0.078 | 0.131 |
| trained_all_vd | boosting | 2294 | 0.918 | 0.096 | 0.304 |  | 0.040 | 0.091 |
| trained_vd_le_80 | logistic | 2294 | 0.902 | 0.112 | 0.356 |  | 0.066 | 0.117 |
| trained_vd_le_80 | random_forest | 2294 | 0.901 | 0.105 | 0.331 |  | 0.339 | 0.409 |
| trained_vd_le_80 | boosting | 2294 | 0.910 | 0.102 | 0.319 |  | 0.183 | 0.332 |

## E2: orçamento de simulação equivalente

- mae_mc_1: 0.114
- mae_mc_5: 0.057
- mae_mc_10: 0.039
- mae_mc_30: 0.023
- mae_mc_100: 0.014
- ms_per_simulation: 2.083
- mae_model: 0.101
- ms_per_prediction_with_shap: 4.854

Ameaças fora do treino em E1a: blood_lady, blood_titan, feral_hog, jaguar, kerberos, police_chief.
