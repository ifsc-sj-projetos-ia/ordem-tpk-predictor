| modelo | calibração | conjunto | n | MAE | MAE saturados (n) | MAE meio (n) | MAE faixa 0,1-0,9 [IC 95%] (n) | piso de ruído | Brier excedente |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | shipped | reference | 300 | 0.059 | 0.023 (189) | 0.122 (111) | 0.140 [0.117; 0.167] (67) | 0.048 | 0.0128 |
| final | shipped | high_vd | 200 | 0.051 | 0.022 (173) | 0.238 (27) | 0.240 [0.157; 0.336] (15) | 0.018 | 0.0164 |
| final | shipped | high_vd_boundary | 1000 | 0.074 | 0.036 (758) | 0.196 (242) | 0.219 [0.192; 0.248] (154) | 0.034 | 0.0232 |
| final | raw | reference | 300 | 0.059 | 0.023 (189) | 0.122 (111) | 0.140 [0.117; 0.167] (67) | 0.048 | 0.0128 |
| final | raw | high_vd | 200 | 0.051 | 0.022 (173) | 0.238 (27) | 0.240 [0.157; 0.336] (15) | 0.018 | 0.0164 |
| final | raw | high_vd_boundary | 1000 | 0.074 | 0.036 (758) | 0.196 (242) | 0.219 [0.192; 0.248] (154) | 0.034 | 0.0232 |

| modelo | calibração | Brier teste | log loss teste | ROC-AUC teste |
| --- | --- | --- | --- | --- |
| final | shipped | 0.0720 | 0.2326 | 0.9352 |
| final | raw | 0.0720 | 0.2326 | 0.9352 |
