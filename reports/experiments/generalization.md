# Experimentos de generalização

## Sem as features de VD (split do relatório)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_features | logistic | 10001 | 0.953 | 0.086 | 0.277 | 0.075 | 0.015 | 0.015 |
| all_features | random_forest | 10001 | 0.957 | 0.082 | 0.267 | 0.076 | 0.026 | 0.031 |
| all_features | boosting | 10001 | 0.959 | 0.080 | 0.259 | 0.068 | 0.015 | 0.016 |
| without_vd | logistic | 10001 | 0.948 | 0.090 | 0.290 | 0.084 | 0.014 | 0.017 |
| without_vd | random_forest | 10001 | 0.953 | 0.085 | 0.277 | 0.080 | 0.035 | 0.039 |
| without_vd | boosting | 10001 | 0.955 | 0.084 | 0.271 | 0.075 | 0.015 | 0.019 |

## E1a: ameaças fora do treino (só encontros com elas)

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_with_them | logistic | 3641 | 0.954 | 0.083 | 0.266 | 0.078 | 0.005 | 0.012 |
| trained_with_them | random_forest | 3641 | 0.957 | 0.081 | 0.260 | 0.078 | 0.017 | 0.028 |
| trained_with_them | boosting | 3641 | 0.960 | 0.078 | 0.252 | 0.068 | 0.005 | 0.014 |
| held_out | logistic | 3641 | 0.954 | 0.083 | 0.267 | 0.079 | 0.005 | 0.012 |
| held_out | random_forest | 3641 | 0.957 | 0.082 | 0.265 | 0.085 | 0.021 | 0.036 |
| held_out | boosting | 3641 | 0.959 | 0.079 | 0.254 | 0.067 | 0.005 | 0.026 |

## E1b: treino com VD máximo <= 80, teste em VD 100-140 e VD alto

| variante | modelo | n_test | roc_auc | brier | log_loss | mae_reference | mae_high_vd | mae_high_vd_boundary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trained_all_vd | logistic | 2386 | 0.922 | 0.099 | 0.322 |  | 0.015 | 0.015 |
| trained_all_vd | random_forest | 2386 | 0.931 | 0.095 | 0.306 |  | 0.026 | 0.031 |
| trained_all_vd | boosting | 2386 | 0.937 | 0.092 | 0.296 |  | 0.015 | 0.016 |
| trained_vd_le_80 | logistic | 2386 | 0.918 | 0.119 | 0.405 |  | 0.016 | 0.017 |
| trained_vd_le_80 | random_forest | 2386 | 0.915 | 0.106 | 0.341 |  | 0.088 | 0.127 |
| trained_vd_le_80 | boosting | 2386 | 0.919 | 0.105 | 0.341 |  | 0.031 | 0.069 |

## E2: orçamento de simulação equivalente

- mae_mc_1: 0.106
- mae_mc_5: 0.055
- mae_mc_10: 0.038
- mae_mc_30: 0.020
- mae_mc_100: 0.015
- ms_per_simulation: 0.284
- mae_model: 0.068
- ms_per_prediction_with_shap: 5.850

Ameaças fora do treino em E1a: blood_lady, blood_titan, feral_hog, jaguar, kerberos, police_chief.
