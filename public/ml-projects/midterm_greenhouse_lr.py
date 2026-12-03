import numpy as np
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    mean_squared_error, accuracy_score, precision_score,
    recall_score, roc_auc_score, confusion_matrix, ConfusionMatrixDisplay
)

# 1. SYNTHETIC DATASET GENERATOR (N = 1500, D = 5 Greenhouse Sensors)
np.random.seed(42)
N = 1500
temp = np.random.normal(24.0, 4.5, N)          # x^(1): Temperature (C)
humidity = np.random.normal(65.0, 14.0, N)     # x^(2): Humidity (%)
soil_moist = np.random.uniform(20.0, 80.0, N)  # x^(3): Soil Moisture (%)
light = np.random.uniform(150.0, 850.0, N)     # x^(4): Light PAR (umol/m2/s)
ec = np.random.normal(1.8, 0.45, N)            # x^(5): Nutrient EC (mS/cm)

X = np.column_stack([temp, humidity, soil_moist, light, ec])

# Target A (Regression): Daily Biomass Growth (g/day) with sensor noise sigma=0.45
y_reg = (1.5 + 0.01 * light + 1.6 * ec + 0.04 * soil_moist
         - 0.12 * np.abs(temp - 23.5) + np.random.normal(0, 0.45, N))

# Target B (Binary Classification): Irrigation Needed (1) vs Optimal (0)
z_true = -0.15 * (soil_moist - 45.0) + 0.25 * (temp - 25.0) - 0.05 * (humidity - 60.0)
prob_true = 1.0 / (1.0 + np.exp(-z_true))
y_bin = (prob_true >= 0.5).astype(int)

# 2. THREE-SET SPLIT: 70% Train, 15% Validation, 15% Test (Burkov Sec. 5.3)
X_train, X_temp, yr_tr, yr_tmp, yb_tr, yb_tmp = train_test_split(
    X, y_reg, y_bin, test_size=0.30, random_state=42
)
X_val, X_test, yr_val, yr_te, yb_val, yb_te = train_test_split(
    X_temp, yr_tmp, yb_tmp, test_size=0.50, random_state=42
)

# 3. LINEAR REGRESSION VIA GRADIENT DESCENT (Burkov Sec. 4.2 + L2 Reg Sec. 5.5)
def train_linear_gd(X_data, y_data, alpha=0.05, epochs=300, C_l2=0.0):
    N_s, D = X_data.shape
    w = np.zeros(D)
    b = 0.0
    mse_hist = []
    for _ in range(epochs):
        y_hat = np.dot(X_data, w) + b
        error = y_data - y_hat
        mse_hist.append(np.mean(error ** 2))
        dl_dw = (-2.0 / N_s) * np.dot(X_data.T, error) + 2.0 * C_l2 * w
        dl_db = (-2.0 / N_s) * np.sum(error)
        w -= alpha * dl_dw
        b -= alpha * dl_db
    return w, b, mse_hist

# Baseline: Unstandardized features (requires tiny alpha=1e-7 to avoid overflow)
w_raw, b_raw, hist_raw = train_linear_gd(X_train, yr_tr, alpha=1e-7, epochs=300)
val_mse_raw = mean_squared_error(yr_val, np.dot(X_val, w_raw) + b_raw)

# Optimization: Z-Score Standardization + Validation Grid Search
scaler = StandardScaler()
X_tr_s = scaler.fit_transform(X_train)
X_val_s = scaler.transform(X_val)
X_te_s = scaler.transform(X_test)

best_val_mse = float('inf')
best_params = None
for alpha_cand in [0.005, 0.02, 0.05]:
    for c_cand in [0.0, 0.001, 0.01]:
        w_c, b_c, _ = train_linear_gd(X_tr_s, yr_tr, alpha=alpha_cand, epochs=300, C_l2=c_cand)
        v_mse = mean_squared_error(yr_val, np.dot(X_val_s, w_c) + b_c)
        if v_mse < best_val_mse:
            best_val_mse = v_mse
            best_params = (alpha_cand, c_cand)

w_opt, b_opt, hist_opt = train_linear_gd(
    X_tr_s, yr_tr, alpha=best_params[0], epochs=300, C_l2=best_params[1]
)
yr_test_pred = np.dot(X_te_s, w_opt) + b_opt
test_mse_opt = mean_squared_error(yr_te, yr_test_pred)

print("=== MIDTERM: LINEAR REGRESSION (BIOMASS GROWTH) ===")
print(f"Baseline (Unscaled) Val MSE : {val_mse_raw:.4f}")
print(f"Tuned Hyperparameters       : alpha={best_params[0]}, L2 C={best_params[1]}")
print(f"Optimized Validation MSE    : {best_val_mse:.4f}")
print(f"Final Test MSE              : {test_mse_opt:.4f} (RMSE = {np.sqrt(test_mse_opt):.3f} g/day)")
print(f"Learned Weights w*          : {np.round(w_opt, 3)}, Bias b*: {b_opt:.3f}\n")

# 4. LOGISTIC REGRESSION (IRRIGATION TRIGGER - Burkov Sec. 3.2 & 5.6)
best_c_log, best_val_acc = 1.0, 0.0
for c_val in [0.01, 0.1, 1.0, 10.0]:
    clf = LogisticRegression(C=c_val, random_state=42).fit(X_tr_s, yb_tr)
    acc = accuracy_score(yb_val, clf.predict(X_val_s))
    if acc > best_val_acc:
        best_val_acc, best_c_log = acc, c_val

log_opt = LogisticRegression(C=best_c_log, random_state=42).fit(X_tr_s, yb_tr)
yb_pred = log_opt.predict(X_te_s)
yb_prob = log_opt.predict_proba(X_te_s)[:, 1]

print("=== MIDTERM: LOGISTIC REGRESSION (IRRIGATION CLASSIFICATION) ===")
print(f"Tuned C*        : {best_c_log}")
print(f"Test Accuracy   : {accuracy_score(yb_te, yb_pred)*100:.2f}%")
print(f"Test Precision  : {precision_score(yb_te, yb_pred):.4f}")
print(f"Test Recall     : {recall_score(yb_te, yb_pred):.4f}")
print(f"Test ROC-AUC    : {roc_auc_score(yb_te, yb_prob):.4f}")

# Generate Presentation Figures
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
axes[0].plot(hist_raw, label='Unscaled Baseline (lr=1e-7)', linestyle='--', color='#b71c1c')
axes[0].plot(hist_opt, label='Standardized + Tuned (lr=0.05)', linewidth=2, color='#1b5e20')
axes[0].set_title('Midterm 1: Gradient Descent MSE Convergence')
axes[0].set_xlabel('Epoch')
axes[0].set_ylabel('Mean Squared Error (MSE)')
axes[0].legend()

ConfusionMatrixDisplay.from_predictions(
    yb_te, yb_pred, display_labels=['Optimal (0)', 'Irrigate (1)'],
    ax=axes[1], cmap='Blues', colorbar=False
)
axes[1].set_title(f'Midterm 2: Logistic Test Matrix (AUC={roc_auc_score(yb_te, yb_prob):.3f})')
plt.tight_layout()
plt.savefig('midterm_results.png', dpi=200)
plt.show()
