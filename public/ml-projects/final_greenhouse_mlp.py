import numpy as np
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix, ConfusionMatrixDisplay
)

# 1. SYNTHETIC DATASET GENERATOR (Non-Linear 3-Class Plant Stress, N = 1500)
np.random.seed(42)
N = 1500
temp = np.random.normal(24.0, 4.5, N)          # x^(1): Temperature (C)
humidity = np.random.normal(65.0, 14.0, N)     # x^(2): Humidity (%)
soil_moist = np.random.uniform(20.0, 80.0, N)  # x^(3): Soil Moisture (%)
light = np.random.uniform(150.0, 850.0, N)     # x^(4): Light PAR
ec = np.random.normal(1.8, 0.45, N)            # x^(5): Nutrient EC

X = np.column_stack([temp, humidity, soil_moist, light, ec])

# Multiclass Labels y in {0, 1, 2}:
# 0 = Healthy
# 1 = Water/Heat Stress (non-linear interaction: moderate dryness + heat, or extreme thresholds)
# 2 = Nutrient Imbalance (non-linear two-sided bounds: EC < 1.15 OR EC > 2.45)
y = np.zeros(N, dtype=int)
water_heat_stress = ((soil_moist < 36) & (temp > 25)) | (soil_moist < 26) | (temp > 31)
nutrient_stress = (ec < 1.15) | (ec > 2.45)
y[water_heat_stress] = 1
y[nutrient_stress & ~water_heat_stress] = 2

# 2. THREE-SET SPLIT: 70% Train, 15% Validation, 15% Test (Burkov Sec. 5.3)
X_train, X_temp, y_tr, y_tmp = train_test_split(
    X, y, test_size=0.30, stratify=y, random_state=42
)
X_val, X_test, y_val, y_te = train_test_split(
    X_temp, y_tmp, test_size=0.50, stratify=y_tmp, random_state=42
)

# 3. Z-SCORE STANDARDIZATION (Burkov Sec. 5.1.4)
scaler = StandardScaler()
X_tr_s = scaler.fit_transform(X_train)
X_val_s = scaler.transform(X_val)
X_te_s = scaler.transform(X_test)

# 4. BASELINE MODEL: Linear Softmax Regression (Demonstrating Underfitting)
linear_softmax = LogisticRegression(max_iter=500, random_state=42)
linear_softmax.fit(X_tr_s, y_tr)
val_acc_lin = accuracy_score(y_val, linear_softmax.predict(X_val_s))
test_acc_lin = accuracy_score(y_te, linear_softmax.predict(X_te_s))

# 5. NEURAL NETWORK (MLP) ARCHITECTURE & L2 TUNING (Burkov Ch. 6 & Sec. 5.7)
architectures = [(8,), (32, 16), (64, 32)]
alphas_l2 = [0.001, 0.01, 0.1]

best_val_acc = 0.0
best_cfg = None
best_mlp = None

for arch in architectures:
    for l2_reg in alphas_l2:
        mlp = MLPClassifier(
            hidden_layer_sizes=arch,
            activation='relu',          # ReLU hidden layers (Sec. 6.1.2)
            solver='adam',              # Minibatch SGD variant (Sec. 4.2)
            alpha=l2_reg,               # L2 penalty C||W||^2 (Sec. 5.5)
            early_stopping=True,        # Validation checkpointing (Sec. 8.4)
            validation_fraction=0.15,
            max_iter=400,
            random_state=42
        )
        mlp.fit(X_tr_s, y_tr)
        v_acc = accuracy_score(y_val, mlp.predict(X_val_s))
        if v_acc > best_val_acc:
            best_val_acc = v_acc
            best_cfg = (arch, l2_reg)
            best_mlp = mlp

y_test_pred = best_mlp.predict(X_te_s)
test_acc_mlp = accuracy_score(y_te, y_test_pred)

print("=== FINAL: MULTICLASS PLANT STRESS (LINEAR BASELINE vs. MLP ANN) ===")
print(f"1. Linear Softmax Baseline -> Val Acc: {val_acc_lin*100:.2f}%, Test Acc: {test_acc_lin*100:.2f}%")
print(f"2. Optimal MLP Config      -> Hidden Layers={best_cfg[0]}, L2 alpha={best_cfg[1]}")
print(f"3. Optimized MLP Val Acc   -> {best_val_acc*100:.2f}%")
print(f"4. Final MLP Test Acc      -> {test_acc_mlp*100:.2f}%\n")
print("Per-Class Test Evaluation:")
print(classification_report(
    y_te, y_test_pred,
    target_names=['Healthy (0)', 'Water/Heat Stress (1)', 'Nutrient Imbalance (2)']
))

# Generate Presentation Figures
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
axes[0].plot(best_mlp.loss_curve_, color='#2e7d32', linewidth=2)
axes[0].set_title(f'Final: MLP {best_cfg[0]} Training Loss Curve')
axes[0].set_xlabel('Epoch')
axes[0].set_ylabel('Cross-Entropy Loss')

ConfusionMatrixDisplay.from_predictions(
    y_te, y_test_pred, display_labels=['Healthy', 'Water/Heat', 'Nutrient'],
    ax=axes[1], cmap='Greens', colorbar=False
)
axes[1].set_title(f'Final: MLP Test Matrix (Acc={test_acc_mlp*100:.1f}%)')
plt.tight_layout()
plt.savefig('final_results.png', dpi=200)
plt.show()
