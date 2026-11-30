| modelo | calibração | conjunto | n | MAE | MAE saturados (n) | MAE meio (n) | MAE faixa 0,1-0,9 [IC 95%] (n) | piso de ruído | Brier excedente |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | shipped | reference | 300 | 0.101 | 0.055 (174) | 0.164 (126) | 0.173 [0.144; 0.202] (88) | 0.061 | 0.0298 |
| final | shipped | high_vd | 200 | 0.040 | 0.019 (176) | 0.187 (24) | 0.190 [0.126; 0.258] (20) | 0.020 | 0.0102 |
| final | shipped | high_vd_boundary | 1000 | 0.091 | 0.048 (732) | 0.207 (268) | 0.215 [0.190; 0.241] (178) | 0.038 | 0.0288 |
| final | raw | reference | 300 | 0.101 | 0.055 (174) | 0.164 (126) | 0.173 [0.144; 0.202] (88) | 0.061 | 0.0298 |
| final | raw | high_vd | 200 | 0.040 | 0.019 (176) | 0.187 (24) | 0.190 [0.126; 0.258] (20) | 0.020 | 0.0102 |
| final | raw | high_vd_boundary | 1000 | 0.091 | 0.048 (732) | 0.207 (268) | 0.215 [0.190; 0.241] (178) | 0.038 | 0.0288 |

| modelo | calibração | Brier teste | log loss teste | ROC-AUC teste |
| --- | --- | --- | --- | --- |
| final | shipped | 0.0924 | 0.2905 | 0.9325 |
| final | raw | 0.0924 | 0.2905 | 0.9325 |
