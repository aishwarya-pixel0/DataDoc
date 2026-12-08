export interface LearningTopic {
  id: string;
  title: string;
  category: "Statistics" | "Data Quality" | "Preprocessing" | "Machine Learning";
  definition: string;
  formula: string;
  workedExample: string;
  pythonCode: string;
  advantages: string[];
  limitations: string[];
  usedInDataDoctor: { module: string; path: string; how: string };
  chartKind:
    | "central_tendency"
    | "dispersion"
    | "iqr"
    | "skewness"
    | "scaling"
    | "imbalance"
    | "overfitting"
    | "correlation";
}

export const LEARNING_TOPICS: LearningTopic[] = [
  {
    id: "central_tendency",
    title: "Mean, Median, and Mode",
    category: "Statistics",
    definition:
      "Measures of central tendency describe the typical or center value of a dataset. The mean is the arithmetic average, the median is the middle value when sorted, and the mode is the most frequent value.",
    formula: "Mean: x̄ = (1/n) Σ xᵢ   |   Median: middle sorted value   |   Mode: argmax_x count(x)",
    workedExample:
      "For scores [60, 65, 70, 75, 200]: Mean = 94 (pulled upward by 200), whereas Median = 70 (robust to the outlier).",
    pythonCode: `import pandas as pd
s = pd.Series([60, 65, 70, 75, 200])
print("Mean:", s.mean(), "Median:", s.median(), "Mode:", s.mode().iloc[0])`,
    advantages: [
      "Mean uses every observation and is mathematically convenient.",
      "Median resists extreme outliers and heavy skewness.",
      "Mode works for both categorical and numerical data.",
    ],
    limitations: [
      "Mean is sensitive to outliers and skewed tails.",
      "Median ignores exact magnitudes of extreme values.",
      "Continuous variables may have no meaningful repeated mode.",
    ],
    usedInDataDoctor: {
      module: "Dataset Profiling & Missing Values",
      path: "/app/missing",
      how: "DataDoctor inspects skewness before recommending mean vs median imputation for missing numerical values.",
    },
    chartKind: "central_tendency",
  },
  {
    id: "dispersion",
    title: "Variance and Standard Deviation",
    category: "Statistics",
    definition:
      "Variance measures the average squared distance from the mean, while standard deviation is its square root—bringing spread back into the original unit of measurement.",
    formula: "s² = (1 / (n - 1)) Σ (xᵢ - x̄)²   |   s = √s²",
    workedExample:
      "For [10, 20, 30, 40, 50] with mean 30: squared deviations sum to 1000. Sample variance s² = 1000 / 4 = 250, and std dev s ≈ 15.81.",
    pythonCode: `import numpy as np
x = np.array([10, 20, 30, 40, 50])
print("Sample Var:", x.var(ddof=1), "Sample Std:", x.std(ddof=1))`,
    advantages: [
      "Quantifies spread cleanly in original units (std dev).",
      "Core building block of Z-score standardization and parametric tests.",
    ],
    limitations: [
      "Squaring deviations magnifies sensitivity to outliers.",
      "Not meaningful for heavily skewed or categorical features.",
    ],
    usedInDataDoctor: {
      module: "Outlier Detection & Dataset Profiling",
      path: "/app/outliers",
      how: "Used to compute Z-scores (with zero-std safety) and StandardScaler transformations.",
    },
    chartKind: "dispersion",
  },
  {
    id: "quartiles_iqr",
    title: "Quartiles and Interquartile Range (IQR)",
    category: "Statistics",
    definition:
      "Quartiles divide sorted observations into four equal quarters. Q1 is the 25th percentile, Q3 is the 75th percentile, and IQR = Q3 - Q1 captures the spread of the middle 50% of data.",
    formula: "IQR = Q3 - Q1   |   Lower Fence = Q1 - k·IQR   |   Upper Fence = Q3 + k·IQR",
    workedExample:
      "If Q1 = 50, Q3 = 70, then IQR = 20. With k = 1.5, values below 20 or above 100 are flagged as IQR outliers.",
    pythonCode: `import numpy as np
q1, q3 = np.percentile(data, [25, 75])
iqr = q3 - q1
lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr`,
    advantages: [
      "Completely robust to extreme tail outliers.",
      "Works well for skewed distributions and box-plot summaries.",
    ],
    limitations: [
      "Ignores tail shape beyond Q1 and Q3.",
      "Can flag too many points on multimodal or discrete distributions.",
    ],
    usedInDataDoctor: {
      module: "Outlier Detection & RobustScaler",
      path: "/app/outliers",
      how: "Drives interactive IQR outlier bounds, box plots, and RobustScaler scaling.",
    },
    chartKind: "iqr",
  },
  {
    id: "skewness_kurtosis",
    title: "Skewness and Kurtosis",
    category: "Statistics",
    definition:
      "Skewness measures distribution asymmetry (positive = long right tail, negative = long left tail). Excess kurtosis measures tail heaviness relative to a normal distribution.",
    formula: "Skewness = E[((X - μ)/σ)³]   |   Excess Kurtosis = E[((X - μ)/σ)⁴] - 3",
    workedExample:
      "Household income is typically right-skewed (skewness > +1) because a small number of earners have very high incomes.",
    pythonCode: `import pandas as pd
print("Skew:", df["Annual_Income"].skew(), "Kurtosis:", df["Annual_Income"].kurt())`,
    advantages: [
      "Guides choice between mean vs median imputation.",
      "Identifies when log1p or square-root transforms can stabilize distributions.",
    ],
    limitations: [
      "Higher-order moments are sensitive to tiny sample sizes and single extreme points.",
    ],
    usedInDataDoctor: {
      module: "Recommendation Engine & Feature Analysis",
      path: "/app/features",
      how: "Features with |skew| ≥ 1.0 trigger median imputation and log/robust-scaling recommendations.",
    },
    chartKind: "skewness",
  },
  {
    id: "missing_data",
    title: "Missing Data Mechanisms (MCAR, MAR, MNAR)",
    category: "Data Quality",
    definition:
      "Missing Completely At Random (MCAR) means gaps are unrelated to any data; Missing At Random (MAR) depends on observed features; Missing Not At Random (MNAR) depends on the unobserved missing value itself.",
    formula: "MCAR: P(M|X_obs, X_mis) = P(M)   |   MAR: P(M|X_obs, X_mis) = P(M|X_obs)",
    workedExample:
      "If older respondents skip an income question more often, missingness depends on Age (MAR)—so KNN or multivariate imputation outperforms global mean imputation.",
    pythonCode: `from sklearn.impute import SimpleImputer, KNNImputer
imp = KNNImputer(n_neighbors=5)
X_imputed = imp.fit_transform(X_train)`,
    advantages: [
      "Clarifies whether dropping rows biases your sample or is safe.",
      "Prevents naive imputation when missingness itself is predictive (MNAR).",
    ],
    limitations: [
      "MAR vs MNAR cannot be proven from observed data alone without domain knowledge.",
    ],
    usedInDataDoctor: {
      module: "Missing Values",
      path: "/app/missing",
      how: "Visualizes missingness heatmaps and explains disadvantages and inappropriate conditions for every imputer.",
    },
    chartKind: "central_tendency",
  },
  {
    id: "outlier_detection",
    title: "Outlier Detection (IQR, Z-Score, Isolation Forest)",
    category: "Data Quality",
    definition:
      "Univariate rules (IQR, Z-score) flag extreme single-column values, whereas Isolation Forest isolates multivariate anomalies by measuring how quickly random trees separate a point.",
    formula: "Z = (x - μ) / σ   |   Isolation Forest anomaly score based on average tree path length E(h(x))",
    workedExample:
      "Someone earning $150k with a 320 credit score might look normal in 1D histograms, yet stands out as a multivariate anomaly to Isolation Forest.",
    pythonCode: `from sklearn.ensemble import IsolationForest
iso = IsolationForest(contamination=0.05, random_state=42)
flags = iso.fit_predict(X_numeric)  # -1 = anomaly`,
    advantages: [
      "Combining IQR, Z-score, and Isolation Forest separates univariate spikes from multivariate anomalies.",
    ],
    limitations: [
      "An outlier is NOT automatically an error—it may be a valid rare event.",
    ],
    usedInDataDoctor: {
      module: "Outlier Detection",
      path: "/app/outliers",
      how: "Runs all three algorithms side by side with agreement counts and scatter plots.",
    },
    chartKind: "iqr",
  },
  {
    id: "correlation",
    title: "Correlation & Multicollinearity",
    category: "Statistics",
    definition:
      "Pearson correlation measures linear association between two continuous variables, while Spearman rank correlation captures any monotonic relationship even if curved.",
    formula: "r = Cov(X, Y) / (σ_X · σ_Y)   ∈ [-1, +1]",
    workedExample:
      "Annual_Income and Monthly_Income_Approx have r ≈ 0.99—creating multicollinearity that makes linear regression weights unstable.",
    pythonCode: `pearson = df.corr(method="pearson", numeric_only=True)
spearman = df.corr(method="spearman", numeric_only=True)`,
    advantages: [
      "Surfaces redundant features and potential target leakage candidates quickly.",
    ],
    limitations: [
      "Correlation does not imply causation, and Pearson r = 0 can still hide nonlinear U-shaped curves.",
    ],
    usedInDataDoctor: {
      module: "Feature Analysis",
      path: "/app/features",
      how: "Generates Pearson/Spearman heatmaps, multicollinearity warnings, and target association rankings.",
    },
    chartKind: "correlation",
  },
  {
    id: "feature_scaling",
    title: "Feature Scaling (Standard, MinMax, Robust)",
    category: "Preprocessing",
    definition:
      "Scaling aligns numerical feature magnitudes so distance-based models (KNN, SVM) and gradient-based models (Logistic/Ridge Regression) treat features fairly.",
    formula: "Standard: (x - μ)/σ   |   MinMax: (x - min)/(max - min)   |   Robust: (x - median)/IQR",
    workedExample:
      "Without scaling, Annual_Income (10,000–200,000) completely swamps Debt_To_Income (0.05–0.65) in KNN Euclidean distance.",
    pythonCode: `from sklearn.preprocessing import RobustScaler
scaler = RobustScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)`,
    advantages: [
      "StandardScaler centers unit variance; RobustScaler resists outliers; MinMax bounds values to [0, 1].",
    ],
    limitations: [
      "Tree-based models do not benefit from scaling, and fitting scalers before train-test split leaks test statistics.",
    ],
    usedInDataDoctor: {
      module: "Data Preprocessing & ML Playground",
      path: "/app/preprocessing",
      how: "Available interactively in Preprocessing and as a train-only pipeline step in ML Playground.",
    },
    chartKind: "scaling",
  },
  {
    id: "categorical_encoding",
    title: "Categorical Encoding (One-Hot vs Ordinal)",
    category: "Preprocessing",
    definition:
      "Machine learning equations require numbers. One-Hot Encoding creates binary indicator columns for nominal categories; Ordinal Encoding assigns ordered integers when categories have a natural rank.",
    formula: "One-Hot: k categories → k binary indicators {0, 1}   |   Ordinal: Low→0, Medium→1, High→2",
    workedExample:
      "Department ('CS', 'Physics', 'Math') has no inherent order → One-Hot. Education ('High School' < 'Bachelor' < 'Master') has rank → Ordinal.",
    pythonCode: `from sklearn.preprocessing import OneHotEncoder
enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
X_train_enc = enc.fit_transform(X_train[["Department"]])`,
    advantages: [
      "One-Hot avoids imposing fake numeric ordering on nominal labels.",
      "Ordinal keeps dimensionality compact for ranked categories.",
    ],
    limitations: [
      "One-Hot explodes dimensionality on high-cardinality columns; group rare labels first.",
    ],
    usedInDataDoctor: {
      module: "Data Preprocessing & ML Playground",
      path: "/app/preprocessing",
      how: "Supports One-Hot, custom-ordered Ordinal encoding, and Rare-Category Grouping.",
    },
    chartKind: "scaling",
  },
  {
    id: "class_imbalance",
    title: "Class Imbalance & Resampling (SMOTE)",
    category: "Machine Learning",
    definition:
      "When one class dominates (e.g., 85% vs 15%), accuracy becomes deceptive. Class weighting penalizes minority errors more heavily, while SMOTE synthesizes new minority examples along line segments between neighbors.",
    formula: "x_new = x_i + λ · (x_neighbor - x_i),   λ ∈ [0, 1]",
    workedExample:
      "On an 82%/18% loan dataset, predicting 'Approved' for everyone scores 82% accuracy but 0% minority recall.",
    pythonCode: `from imblearn.pipeline import Pipeline
from imblearn.over_sampling import SMOTE
pipe = Pipeline([("prep", preprocessor), ("smote", SMOTE(random_state=42)), ("clf", model)])`,
    advantages: [
      "Improves minority-class recall and F1-score without discarding majority examples.",
    ],
    limitations: [
      "Must NEVER be applied before splitting train/test—synthetic neighbors would leak across the split.",
    ],
    usedInDataDoctor: {
      module: "Class Imbalance & ML Playground",
      path: "/app/imbalance",
      how: "Checks SMOTE feasibility and runs imblearn Pipelines strictly on training data.",
    },
    chartKind: "imbalance",
  },
  {
    id: "data_leakage",
    title: "Data Leakage",
    category: "Machine Learning",
    definition:
      "Data leakage happens when information from outside the training set—either future target-derived columns or test-set statistics during scaling/imputation/SMOTE—contaminates model training.",
    formula: "Rule: fit(X_train, y_train) → transform(X_test)   (NEVER fit on X_full)",
    workedExample:
      "Applying SMOTE before train_test_split creates near-identical synthetic twins in both train and test sets, producing fake 99% accuracy.",
    pythonCode: `X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
pipe.fit(X_train, y_train)
score = pipe.score(X_test, y_test)`,
    advantages: [
      "Preventing leakage guarantees realistic generalization estimates on unseen production data.",
    ],
    limitations: [
      "Target leakage from post-outcome columns still requires domain review (e.g., 'Discharge_Date' predicting hospital admission).",
    ],
    usedInDataDoctor: {
      module: "ML Playground & Feature Analysis",
      path: "/app/ml",
      how: "Flags suspiciously high target associations and wraps all ML steps inside Scikit-learn Pipelines.",
    },
    chartKind: "overfitting",
  },
  {
    id: "train_test_split",
    title: "Train-Test Splitting",
    category: "Machine Learning",
    definition:
      "Partitioning data into an isolated training set (to fit parameters) and held-out test set (to estimate real-world error) measures generalization rather than memorization.",
    formula: "D = D_train ∪ D_test,   D_train ∩ D_test = ∅   (typically 80% / 20%)",
    workedExample:
      "Using stratify=y on imbalanced classification keeps the exact same minority proportion in both train and test splits.",
    pythonCode: `from sklearn.model_selection import train_test_split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)`,
    advantages: [
      "Simple, fast, and provides an unbiased benchmark when the test set stays untouched.",
    ],
    limitations: [
      "Single small test splits can vary by random seed; fix random_state when comparing pipelines.",
    ],
    usedInDataDoctor: {
      module: "ML Playground",
      path: "/app/ml",
      how: "Uses a shared held-out test split and random seed to compare Baseline vs Configured Pipelines fairly.",
    },
    chartKind: "overfitting",
  },
  {
    id: "overfitting_underfitting",
    title: "Overfitting and Underfitting",
    category: "Machine Learning",
    definition:
      "Underfitting occurs when a model is too simple to capture signal (high bias). Overfitting occurs when a flexible model memorizes training noise (high variance) and fails on the test set.",
    formula: "Expected Test Error = Bias² + Variance + Irreducible Noise",
    workedExample:
      "An unconstrained Decision Tree (max_depth=None) can achieve 100% training accuracy while scoring lower on test data than a regularized depth-4 tree.",
    pythonCode: `from sklearn.tree import DecisionTreeClassifier
clf = DecisionTreeClassifier(max_depth=5, min_samples_split=10, random_state=42)`,
    advantages: [
      "Understanding the bias-variance trade-off guides hyperparameter tuning (C, alpha, max_depth, k).",
    ],
    limitations: [
      "Optimal complexity depends on dataset size, noise level, and feature signal.",
    ],
    usedInDataDoctor: {
      module: "ML Playground",
      path: "/app/ml",
      how: "Lets you adjust max_depth, C, alpha, and n_neighbors and observe test metrics immediately.",
    },
    chartKind: "overfitting",
  },
  {
    id: "evaluation_metrics",
    title: "Model Evaluation Metrics",
    category: "Machine Learning",
    definition:
      "Classification metrics (Precision, Recall, F1, ROC-AUC) evaluate class predictions and error trade-offs; Regression metrics (MAE, MSE, RMSE, R²) measure continuous prediction error.",
    formula: "F1 = 2·(Precision·Recall)/(Precision+Recall)   |   RMSE = √(mean((y - ŷ)²))   |   R² = 1 - SS_res/SS_tot",
    workedExample:
      "In fraud or disease screening, Recall matters most (catching true positives), whereas Precision matters when false alarms are costly.",
    pythonCode: `from sklearn.metrics import f1_score, roc_auc_score, mean_squared_error, r2_score`,
    advantages: [
      "Multiple complementary metrics prevent misleading single-number conclusions.",
    ],
    limitations: [
      "Accuracy misleads under class imbalance; RMSE heavily penalizes rare large residuals.",
    ],
    usedInDataDoctor: {
      module: "ML Playground",
      path: "/app/ml",
      how: "Computes Confusion Matrices, Classification Reports, ROC-AUC, MAE, MSE, RMSE, and R² automatically.",
    },
    chartKind: "imbalance",
  },
];
