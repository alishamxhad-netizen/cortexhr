# CX-13 · Tuning log

Every round, in the order I ran it. Rounds 0-1 and 4 are scored on the CX-03 folds directly; rounds 2-3 are nested CV (settings chosen on inner folds inside each training fold).

| round | what I tried | ROC-AUC (CX-03 folds) | sd | training ROC-AUC | note |
|---|---|---|---|---|---|
| 0 | LightGBM defaults (31 leaves, 100 trees, learning rate 0.1) | 0.703 | 0.029 | 1 | memorises the training rows |
| 1 | 8 leaves, 300 trees, lr 0.05, min 30 rows per leaf, 80% rows / 80% columns | 0.71 | 0.029 | 0.992 | hand try: it used the CX-03 folds, so its score is not v2's |
| 1 | 4 leaves, 400 trees, lr 0.03, min 50, 80% rows / 60% columns | 0.722 | 0.02 | 0.887 | hand try: it used the CX-03 folds, so its score is not v2's |
| 1 | 4 leaves, 600 trees, lr 0.02, min 50, 50% columns, L2 penalty 5 | 0.723 | 0.02 | 0.865 | hand try: it used the CX-03 folds, so its score is not v2's |
| 1 | 3 leaves, 800 trees, lr 0.02, min 80, 70% rows / 50% columns, L2 10 | 0.724 | 0.017 | 0.832 | hand try: it used the CX-03 folds, so its score is not v2's |
| 1 | depth 2, 800 trees, lr 0.02, min 40, 50% columns | 0.719 | 0.018 | 0.893 | hand try: it used the CX-03 folds, so its score is not v2's |
| 1 | stumps (2 leaves), 600 trees, lr 0.05, min 50, 50% columns | 0.72 | 0.017 | 0.815 | hand try: it used the CX-03 folds, so its score is not v2's |
| 2 | grid A: 24 settings (3/4/8 leaves x 300/800 trees x min 30/80 x L2 0/10), nested CV | 0.723 | 0.02 |  | every fold chose [(3, 300)] (leaves, trees): the smallest corner, so grid B goes smaller |
| 3 | grid B: 48 settings (adds stumps and 150 trees), nested CV = the v2 estimate | 0.718 | 0.021 | 0.809 | best single setting on the outer folds 0.726: the optimistic 'winner's curse' number |
| 4 | final settings for the saved model: {'num_leaves': 3, 'n_estimators': 300, 'min_child_samples': 30, 'reg_lambda': 0.0} | 0.726 | 0.022 | 0.816 | the same tuning on all rows (5-fold = the CX-03 folds); its score here is optimistic, v2's honest score is round 3 |

## Nested CV (round 3): the setting each outer fold chose

| outer_fold | config | num_leaves | n_estimators | min_child_samples | reg_lambda | inner_auc | outer_auc | train_auc |
|---|---|---|---|---|---|---|---|---|
| 1 | 26 | 4 | 150 | 80 | 0 | 0.7383 | 0.6907 | 0.8094 |
| 2 | 8 | 2 | 800 | 30 | 0 | 0.7234 | 0.7497 | 0.7993 |
| 3 | 8 | 2 | 800 | 30 | 0 | 0.7312 | 0.7037 | 0.8081 |
| 4 | 16 | 3 | 300 | 30 | 0 | 0.7173 | 0.7301 | 0.8153 |
| 5 | 16 | 3 | 300 | 30 | 0 | 0.7266 | 0.7177 | 0.8127 |

## All 48 settings (mean over the 5 outer folds)

| config | num_leaves | n_estimators | min_child_samples | reg_lambda | inner_auc | outer_auc | outer_sd | times_chosen |
|---|---|---|---|---|---|---|---|---|
| 16 | 3 | 300 | 30 | 0 | 0.723 | 0.7261 | 0.0219 | 2 |
| 6 | 2 | 300 | 80 | 0 | 0.7229 | 0.7214 | 0.0265 | 0 |
| 8 | 2 | 800 | 30 | 0 | 0.7214 | 0.7241 | 0.0184 | 2 |
| 9 | 2 | 800 | 30 | 10 | 0.7214 | 0.7252 | 0.0178 | 0 |
| 18 | 3 | 300 | 80 | 0 | 0.7214 | 0.7233 | 0.0239 | 0 |
| 11 | 2 | 800 | 80 | 10 | 0.7211 | 0.7251 | 0.0181 | 0 |
| 28 | 4 | 300 | 30 | 0 | 0.7207 | 0.7231 | 0.0217 | 0 |
| 24 | 4 | 150 | 30 | 0 | 0.7206 | 0.7185 | 0.0284 | 0 |
| 4 | 2 | 300 | 30 | 0 | 0.7205 | 0.721 | 0.0255 | 0 |
| 10 | 2 | 800 | 80 | 0 | 0.7205 | 0.7238 | 0.0191 | 0 |
| 14 | 3 | 150 | 80 | 0 | 0.7202 | 0.7136 | 0.0298 | 0 |
| 19 | 3 | 300 | 80 | 10 | 0.72 | 0.7223 | 0.0203 | 0 |
| 17 | 3 | 300 | 30 | 10 | 0.72 | 0.7207 | 0.021 | 0 |
| 12 | 3 | 150 | 30 | 0 | 0.7196 | 0.7181 | 0.0283 | 0 |
| 26 | 4 | 150 | 80 | 0 | 0.7195 | 0.7193 | 0.0266 | 1 |
| 29 | 4 | 300 | 30 | 10 | 0.7189 | 0.7224 | 0.0188 | 0 |
| 30 | 4 | 300 | 80 | 0 | 0.718 | 0.723 | 0.0202 | 0 |
| 31 | 4 | 300 | 80 | 10 | 0.7178 | 0.7226 | 0.0179 | 0 |
| 7 | 2 | 300 | 80 | 10 | 0.7177 | 0.7189 | 0.0236 | 0 |
| 5 | 2 | 300 | 30 | 10 | 0.7172 | 0.7161 | 0.0239 | 0 |
| 21 | 3 | 800 | 30 | 10 | 0.7171 | 0.7237 | 0.017 | 0 |
| 36 | 8 | 150 | 30 | 0 | 0.7168 | 0.7221 | 0.0231 | 0 |
| 23 | 3 | 800 | 80 | 10 | 0.7159 | 0.7222 | 0.0168 | 0 |
| 2 | 2 | 150 | 80 | 0 | 0.7149 | 0.7077 | 0.0337 | 0 |
| 41 | 8 | 300 | 30 | 10 | 0.7145 | 0.7227 | 0.015 | 0 |
| 25 | 4 | 150 | 30 | 10 | 0.7143 | 0.716 | 0.0254 | 0 |
| 38 | 8 | 150 | 80 | 0 | 0.7139 | 0.72 | 0.0242 | 0 |
| 27 | 4 | 150 | 80 | 10 | 0.7133 | 0.7145 | 0.0256 | 0 |
| 13 | 3 | 150 | 30 | 10 | 0.7132 | 0.7126 | 0.0287 | 0 |
| 33 | 4 | 800 | 30 | 10 | 0.7132 | 0.7234 | 0.0184 | 0 |
| 43 | 8 | 300 | 80 | 10 | 0.713 | 0.7254 | 0.0166 | 0 |
| 20 | 3 | 800 | 30 | 0 | 0.7129 | 0.723 | 0.0176 | 0 |
| 15 | 3 | 150 | 80 | 10 | 0.7129 | 0.7111 | 0.0289 | 0 |
| 37 | 8 | 150 | 30 | 10 | 0.7127 | 0.7205 | 0.0216 | 0 |
| 40 | 8 | 300 | 30 | 0 | 0.7122 | 0.7209 | 0.0192 | 0 |
| 0 | 2 | 150 | 30 | 0 | 0.712 | 0.7076 | 0.0351 | 0 |
| 39 | 8 | 150 | 80 | 10 | 0.7109 | 0.7209 | 0.0216 | 0 |
| 35 | 4 | 800 | 80 | 10 | 0.7106 | 0.7209 | 0.0197 | 0 |
| 22 | 3 | 800 | 80 | 0 | 0.7102 | 0.7194 | 0.0199 | 0 |
| 42 | 8 | 300 | 80 | 0 | 0.709 | 0.7199 | 0.0176 | 0 |
| 32 | 4 | 800 | 30 | 0 | 0.7071 | 0.7173 | 0.0196 | 0 |
| 1 | 2 | 150 | 30 | 10 | 0.7068 | 0.702 | 0.0313 | 0 |
| 3 | 2 | 150 | 80 | 10 | 0.7065 | 0.7041 | 0.031 | 0 |
| 45 | 8 | 800 | 30 | 10 | 0.7048 | 0.7175 | 0.0197 | 0 |
| 34 | 4 | 800 | 80 | 0 | 0.7042 | 0.7153 | 0.0213 | 0 |
| 47 | 8 | 800 | 80 | 10 | 0.7029 | 0.7191 | 0.023 | 0 |
| 44 | 8 | 800 | 30 | 0 | 0.6942 | 0.7124 | 0.0177 | 0 |
| 46 | 8 | 800 | 80 | 0 | 0.6939 | 0.7085 | 0.0219 | 0 |
