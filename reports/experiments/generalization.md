# Experimentos de generalização

## Sem as features de VD (split do relatório)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_features | logistic | 10000 | 0.909 | 0.083 | 0.272 | 0.088 | 0.057 | 0.097 |
| all_features | random_forest | 10000 | 0.931 | 0.076 | 0.246 | 0.078 | 0.110 | 0.140 |
| all_features | boosting | 10000 | 0.935 | 0.072 | 0.233 | 0.059 | 0.051 | 0.074 |
| without_vd | logistic | 10000 | 0.906 | 0.085 | 0.277 | 0.092 | 0.067 | 0.109 |
| without_vd | random_forest | 10000 | 0.930 | 0.077 | 0.248 | 0.080 | 0.136 | 0.162 |
| without_vd | boosting | 10000 | 0.933 | 0.073 | 0.237 | 0.063 | 0.056 | 0.085 |

## E1a: ameaças fora do treino (só encontros com elas)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_with_them | logistic | 3529 | 0.905 | 0.078 | 0.263 | 0.074 | 0.061 | 0.109 |
| trained_with_them | random_forest | 3529 | 0.931 | 0.073 | 0.236 | 0.078 | 0.142 | 0.160 |
| trained_with_them | boosting | 3529 | 0.937 | 0.068 | 0.220 | 0.057 | 0.074 | 0.092 |
| held_out | logistic | 3529 | 0.902 | 0.078 | 0.265 | 0.075 | 0.057 | 0.111 |
| held_out | random_forest | 3529 | 0.928 | 0.075 | 0.244 | 0.085 | 0.173 | 0.181 |
| held_out | boosting | 3529 | 0.934 | 0.069 | 0.225 | 0.061 | 0.106 | 0.119 |

## E1b: treino com VD máximo <= 80, teste em VD 100-140 e VD alto

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_all_vd | logistic | 2232 | 0.898 | 0.078 | 0.257 |  | 0.057 | 0.097 |
| trained_all_vd | random_forest | 2232 | 0.904 | 0.077 | 0.253 |  | 0.110 | 0.140 |
| trained_all_vd | boosting | 2232 | 0.913 | 0.073 | 0.238 |  | 0.051 | 0.074 |
| trained_vd_le_80 | logistic | 2232 | 0.895 | 0.086 | 0.282 |  | 0.061 | 0.099 |
| trained_vd_le_80 | random_forest | 2232 | 0.888 | 0.081 | 0.269 |  | 0.388 | 0.362 |
| trained_vd_le_80 | boosting | 2232 | 0.900 | 0.077 | 0.252 |  | 0.256 | 0.266 |

## E2: orçamento de simulação equivalente

- mae_mc_1: 0.100
- mae_mc_5: 0.052
- mae_mc_10: 0.037
- mae_mc_30: 0.022
- mae_mc_100: 0.012
- ms_per_simulation: 6.349
- mae_model: 0.059
- ms_per_prediction_with_shap: 11.007

Ameaças fora do treino em E1a: blood_lady, blood_titan, feral_hog, jaguar, kerberos, police_chief.
