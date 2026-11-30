| modelo | calibração | conjunto | n | MAE | MAE saturados (n) | MAE meio (n) | MAE faixa 0,1-0,9 [IC 95%] (n) | piso de ruído | Brier excedente |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final | shipped | reference | 300 | 0.084 | 0.041 (174) | 0.143 (126) | 0.153 [0.125; 0.184] (88) | 0.061 | 0.0210 |
| final | shipped | high_vd | 200 | 0.029 | 0.015 (176) | 0.132 (24) | 0.140 [0.083; 0.210] (20) | 0.020 | 0.0075 |
| final | shipped | high_vd_boundary | 1000 | 0.081 | 0.038 (732) | 0.199 (268) | 0.221 [0.197; 0.246] (178) | 0.038 | 0.0257 |
| final | raw | reference | 300 | 0.084 | 0.041 (174) | 0.143 (126) | 0.153 [0.125; 0.184] (88) | 0.061 | 0.0210 |
| final | raw | high_vd | 200 | 0.029 | 0.015 (176) | 0.132 (24) | 0.140 [0.083; 0.210] (20) | 0.020 | 0.0075 |
| final | raw | high_vd_boundary | 1000 | 0.081 | 0.038 (732) | 0.199 (268) | 0.221 [0.197; 0.246] (178) | 0.038 | 0.0257 |

| modelo | calibração | Brier teste | log loss teste | ROC-AUC teste |
| --- | --- | --- | --- | --- |
| final | shipped | 0.0849 | 0.2677 | 0.9433 |
| final | raw | 0.0849 | 0.2677 | 0.9433 |
