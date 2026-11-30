# Experimentos de generalização

## Sem as features de VD (split do relatório)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_features | logistic | 10000 | 0.929 | 0.094 | 0.299 | 0.118 | 0.046 | 0.101 |
| all_features | random_forest | 10000 | 0.937 | 0.090 | 0.288 | 0.111 | 0.077 | 0.130 |
| all_features | boosting | 10000 | 0.943 | 0.085 | 0.268 | 0.084 | 0.029 | 0.081 |
| without_vd | logistic | 10000 | 0.921 | 0.099 | 0.314 | 0.129 | 0.048 | 0.104 |
| without_vd | random_forest | 10000 | 0.932 | 0.094 | 0.299 | 0.123 | 0.098 | 0.150 |
| without_vd | boosting | 10000 | 0.937 | 0.090 | 0.282 | 0.100 | 0.033 | 0.090 |

## E1a: ameaças fora do treino (só encontros com elas)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_with_them | logistic | 3649 | 0.922 | 0.098 | 0.308 | 0.134 | 0.049 | 0.117 |
| trained_with_them | random_forest | 3649 | 0.931 | 0.094 | 0.299 | 0.124 | 0.121 | 0.146 |
| trained_with_them | boosting | 3649 | 0.936 | 0.090 | 0.282 | 0.095 | 0.054 | 0.095 |
| held_out | logistic | 3649 | 0.921 | 0.098 | 0.310 | 0.137 | 0.048 | 0.118 |
| held_out | random_forest | 3649 | 0.928 | 0.097 | 0.306 | 0.132 | 0.138 | 0.159 |
| held_out | boosting | 3649 | 0.935 | 0.091 | 0.285 | 0.097 | 0.057 | 0.098 |

## E1b: treino com VD máximo <= 80, teste em VD 100-140 e VD alto

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_all_vd | logistic | 2368 | 0.915 | 0.099 | 0.314 |  | 0.046 | 0.101 |
| trained_all_vd | random_forest | 2368 | 0.924 | 0.095 | 0.304 |  | 0.077 | 0.130 |
| trained_all_vd | boosting | 2368 | 0.934 | 0.087 | 0.278 |  | 0.029 | 0.081 |
| trained_vd_le_80 | logistic | 2368 | 0.920 | 0.100 | 0.321 |  | 0.067 | 0.118 |
| trained_vd_le_80 | random_forest | 2368 | 0.912 | 0.101 | 0.322 |  | 0.321 | 0.399 |
| trained_vd_le_80 | boosting | 2368 | 0.927 | 0.090 | 0.290 |  | 0.120 | 0.264 |

## E2: orçamento de simulação equivalente

- mae_mc_1: 0.114
- mae_mc_5: 0.057
- mae_mc_10: 0.039
- mae_mc_30: 0.023
- mae_mc_100: 0.014
- ms_per_simulation: 2.265
- mae_model: 0.084
- ms_per_prediction_with_shap: 5.985

Ameaças fora do treino em E1a: blood_lady, blood_titan, feral_hog, jaguar, kerberos, police_chief.
