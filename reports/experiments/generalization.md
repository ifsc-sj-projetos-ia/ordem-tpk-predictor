# Experimentos de generalização

## Sem as features de VD (split do relatório)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_features | logistic | 10000 | 0.926 | 0.094 | 0.297 | 0.116 | 0.043 | 0.113 |
| all_features | random_forest | 10000 | 0.935 | 0.089 | 0.284 | 0.099 | 0.078 | 0.127 |
| all_features | boosting | 10000 | 0.939 | 0.085 | 0.268 | 0.078 | 0.031 | 0.084 |
| without_vd | logistic | 10000 | 0.922 | 0.095 | 0.303 | 0.121 | 0.048 | 0.124 |
| without_vd | random_forest | 10000 | 0.934 | 0.089 | 0.286 | 0.103 | 0.087 | 0.138 |
| without_vd | boosting | 10000 | 0.938 | 0.085 | 0.269 | 0.080 | 0.033 | 0.091 |

## E1a: ameaças fora do treino (só encontros com elas)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_with_them | logistic | 3722 | 0.923 | 0.095 | 0.302 | 0.120 | 0.057 | 0.159 |
| trained_with_them | random_forest | 3722 | 0.930 | 0.092 | 0.294 | 0.102 | 0.126 | 0.143 |
| trained_with_them | boosting | 3722 | 0.938 | 0.087 | 0.274 | 0.078 | 0.052 | 0.104 |
| held_out | logistic | 3722 | 0.922 | 0.096 | 0.304 | 0.120 | 0.050 | 0.151 |
| held_out | random_forest | 3722 | 0.926 | 0.095 | 0.303 | 0.108 | 0.155 | 0.168 |
| held_out | boosting | 3722 | 0.935 | 0.088 | 0.280 | 0.084 | 0.064 | 0.127 |

## E1b: treino com VD máximo <= 80, teste em VD 100-140 e VD alto

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_all_vd | logistic | 2413 | 0.910 | 0.097 | 0.309 |  | 0.043 | 0.113 |
| trained_all_vd | random_forest | 2413 | 0.915 | 0.095 | 0.303 |  | 0.078 | 0.127 |
| trained_all_vd | boosting | 2413 | 0.925 | 0.090 | 0.283 |  | 0.031 | 0.084 |
| trained_vd_le_80 | logistic | 2413 | 0.910 | 0.103 | 0.325 |  | 0.057 | 0.105 |
| trained_vd_le_80 | random_forest | 2413 | 0.905 | 0.100 | 0.319 |  | 0.333 | 0.394 |
| trained_vd_le_80 | boosting | 2413 | 0.920 | 0.092 | 0.293 |  | 0.170 | 0.326 |

## E2: orçamento de simulação equivalente

- mae_mc_1: 0.114
- mae_mc_5: 0.057
- mae_mc_10: 0.039
- mae_mc_30: 0.023
- mae_mc_100: 0.014
- ms_per_simulation: 4.353
- mae_model: 0.078
- ms_per_prediction_with_shap: 13.514

Ameaças fora do treino em E1a: blood_lady, blood_titan, feral_hog, jaguar, kerberos, police_chief.
