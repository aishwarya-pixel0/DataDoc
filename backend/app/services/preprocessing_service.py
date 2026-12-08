from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler, RobustScaler, StandardScaler

from app.core.exceptions import InvalidOperationError
from app.utils.serialization import safe_python_repr, sanitize_dataframe_records, sanitize_for_json


OPERATION_METADATA: Dict[str, Dict[str, str]] = {
    "standard_scaler": {
        "title": "StandardScaler (Z-score Standardization)",
        "explanation": "Centers numerical features to mean 0 and unit standard deviation: z = (x - mean) / std.",
        "expected_impact": "Equalizes feature scales for distance-based and linear models (KNN, SVM, Logistic/Ridge Regression).",
    },
    "minmax_scaler": {
        "title": "MinMaxScaler (0–1 Normalization)",
        "explanation": "Rescales numerical features linearly into [0, 1] using (x - min) / (max - min).",
        "expected_impact": "Bounds feature magnitudes strictly within [0, 1]; sensitive to extreme outliers.",
    },
    "robust_scaler": {
        "title": "RobustScaler (Median & IQR Scaling)",
        "explanation": "Centers using the median and scales by the interquartile range (Q3 - Q1).",
        "expected_impact": "Reduces influence of extreme outliers compared to StandardScaler and MinMaxScaler.",
    },
    "log_transform": {
        "title": "Logarithmic Transformation (log1p)",
        "explanation": "Applies log(1 + x) (or shifted log if configured) to compress right-skewed positive distributions.",
        "expected_impact": "Reduces right skewness and stabilizes variance across orders of magnitude.",
    },
    "sqrt_transform": {
        "title": "Square Root Transformation",
        "explanation": "Applies sqrt(x) to moderately right-skewed non-negative numerical values.",
        "expected_impact": "Moderately compresses large values while keeping zero intact.",
    },
    "winsorize_clip": {
        "title": "Clipping / Winsorization",
        "explanation": "Caps values outside lower/upper percentiles or explicit bounds to reduce extreme tail leverage.",
        "expected_impact": "Preserves sample size while preventing extreme values from dominating scalers or regressions.",
    },
    "to_numeric": {
        "title": "Numerical Type Conversion",
        "explanation": "Parses numeric-looking strings into floating/integer numbers; unparseable entries become NaN.",
        "expected_impact": "Enables statistical profiling, scaling, and numerical modeling on formerly text-typed columns.",
    },
    "one_hot_encode": {
        "title": "One-Hot Encoding",
        "explanation": "Creates binary 0/1 indicator columns for each category without imposing artificial ordering.",
        "expected_impact": "Increases column count; replaces nominal text columns with numeric indicators.",
    },
    "ordinal_encode": {
        "title": "Ordinal Encoding",
        "explanation": "Maps ordered categories to integer ranks (0, 1, 2, ...) following your specified category order.",
        "expected_impact": "Preserves rank order in a single numerical column.",
    },
    "normalize_categories": {
        "title": "Category Normalization",
        "explanation": "Trims leading/trailing whitespace, collapses extra spaces, and unifies casing.",
        "expected_impact": "Merges duplicate category spellings (e.g., ' computer science ' and 'Computer Science').",
    },
    "trim_whitespace": {
        "title": "Whitespace Removal",
        "explanation": "Strips leading and trailing whitespace and collapses internal repeated spaces.",
        "expected_impact": "Eliminates invisible formatting differences across categorical labels.",
    },
    "case_normalize": {
        "title": "Case Normalization",
        "explanation": "Converts text labels to consistent lowercase, uppercase, or title case.",
        "expected_impact": "Unifies capitalization variants of identical categories.",
    },
    "replace_categories": {
        "title": "Category Replacement",
        "explanation": "Maps specific category labels to canonical target labels (e.g., 'CS' -> 'Computer Science').",
        "expected_impact": "Consolidates synonyms and shorthand codes cleanly.",
    },
    "rare_category_group": {
        "title": "Rare-Category Grouping",
        "explanation": "Collapses infrequent category levels below the minimum frequency threshold into 'Other'.",
        "expected_impact": "Reduces cardinality and prevents sparse one-hot columns.",
    },
    "rename_columns": {
        "title": "Rename Columns",
        "explanation": "Updates column header names safely without altering underlying row values.",
        "expected_impact": "Improves schema clarity and consistency.",
    },
    "remove_columns": {
        "title": "Remove Columns",
        "explanation": "Drops selected redundant, constant, empty, or identifier columns from the working dataset.",
        "expected_impact": "Reduces dimensionality and removes non-informative columns.",
    },
    "remove_rows": {
        "title": "Remove Selected Rows",
        "explanation": "Deletes the specified row indices from the working dataset.",
        "expected_impact": "Reduces row count by the number of selected indices.",
    },
    "change_dtype": {
        "title": "Change Data Type",
        "explanation": "Converts column(s) to float, int, string, boolean, or datetime.",
        "expected_impact": "Aligns storage types with semantic column meaning.",
    },
    "filter_records": {
        "title": "Filter Records",
        "explanation": "Retains only rows satisfying the specified column condition.",
        "expected_impact": "Subsets dataset rows according to your filter rule.",
    },
    "replace_values": {
        "title": "Replace Values",
        "explanation": "Substitutes a target value (or string) with a replacement value across selected columns.",
        "expected_impact": "Corrects known sentinel values or erroneous entries.",
    },
    "convert_date_format": {
        "title": "Convert Date Format",
        "explanation": "Parses date/time strings and formats them consistently (e.g. %Y-%m-%d) or converts to datetime.",
        "expected_impact": "Standardizes mixed date representations.",
    },
}


def _require_columns(df: pd.DataFrame, columns: List[str], allow_empty: bool = False) -> None:
    if not columns and not allow_empty:
        raise InvalidOperationError("Select at least one column for this transformation.")
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise InvalidOperationError(f"Column(s) not found: {', '.join(missing)}")


def _require_numeric(df: pd.DataFrame, columns: List[str]) -> None:
    non_num = [c for c in columns if not pd.api.types.is_numeric_dtype(df[c])]
    if non_num:
        raise InvalidOperationError(
            f"This operation requires numerical column(s). Non-numerical: {', '.join(non_num)}"
        )


def execute_transformation(
    df: pd.DataFrame,
    operation: str,
    columns: Optional[List[str]] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any], str]:
    """
    Validate prerequisites, apply a preprocessing operation to a copy of df,
    and return (transformed_df, preview_payload, executable_python_code).
    """
    if operation not in OPERATION_METADATA:
        raise InvalidOperationError(f"Unsupported preprocessing operation '{operation}'.")

    cols = list(columns or [])
    p = params or {}
    out = df.copy()
    code_lines: List[str] = []
    rows_before, cols_before = df.shape
    affected_records = rows_before

    if operation in {"standard_scaler", "minmax_scaler", "robust_scaler"}:
        _require_columns(df, cols)
        _require_numeric(df, cols)
        for c in cols:
            if out[c].dropna().empty:
                raise InvalidOperationError(f"Column '{c}' has no non-null values to scale.")
        scaler_cls = {
            "standard_scaler": StandardScaler,
            "minmax_scaler": MinMaxScaler,
            "robust_scaler": RobustScaler,
        }[operation]
        scaler = scaler_cls()
        for c in cols:
            non_null_mask = out[c].notna()
            vals = out.loc[non_null_mask, [c]].to_numpy(dtype=float)
            out.loc[non_null_mask, c] = scaler.fit_transform(vals).ravel()
        cls_name = scaler_cls.__name__
        code_lines.append(f"from sklearn.preprocessing import {cls_name}")
        code_lines.append(f"_scaler = {cls_name}()")
        for c in cols:
            cr = safe_python_repr(c)
            code_lines.append(f"_mask = df[{cr}].notna()")
            code_lines.append(f"df.loc[_mask, {cr}] = _scaler.fit_transform(df.loc[_mask, [{cr}]]).ravel()")

    elif operation == "log_transform":
        _require_columns(df, cols)
        _require_numeric(df, cols)
        shift_if_negative = bool(p.get("shift_if_negative", False))
        for c in cols:
            non_null = out[c].dropna()
            if non_null.empty:
                raise InvalidOperationError(f"Column '{c}' has no non-null values.")
            min_v = float(non_null.min())
            cr = safe_python_repr(c)
            if min_v <= -1.0:
                if not shift_if_negative:
                    raise InvalidOperationError(
                        f"Cannot apply log1p to '{c}' because minimum value is {min_v:.4g} (<= -1). "
                        "Enable 'Shift negative values' or use RobustScaler instead."
                    )
                shift = abs(min_v) + 1.0
                out[c] = np.log1p(out[c] + shift)
                code_lines.append(f"df[{cr}] = np.log1p(df[{cr}] + {shift:.6g})")
            else:
                out[c] = np.log1p(out[c])
                code_lines.append(f"df[{cr}] = np.log1p(df[{cr}])")
        code_lines.insert(0, "import numpy as np")

    elif operation == "sqrt_transform":
        _require_columns(df, cols)
        _require_numeric(df, cols)
        for c in cols:
            non_null = out[c].dropna()
            if non_null.empty:
                raise InvalidOperationError(f"Column '{c}' has no non-null values.")
            min_v = float(non_null.min())
            if min_v < 0:
                raise InvalidOperationError(
                    f"Cannot apply square root to '{c}' because it contains negative values (min = {min_v:.4g})."
                )
            cr = safe_python_repr(c)
            out[c] = np.sqrt(out[c])
            code_lines.append(f"df[{cr}] = np.sqrt(df[{cr}])")
        code_lines.insert(0, "import numpy as np")

    elif operation == "winsorize_clip":
        _require_columns(df, cols)
        _require_numeric(df, cols)
        mode = p.get("mode", "percentile")
        affected_records = 0
        for c in cols:
            cr = safe_python_repr(c)
            s = out[c].dropna()
            if s.empty:
                continue
            if mode == "explicit":
                lb = float(p["lower"]) if p.get("lower") is not None else float(s.min())
                ub = float(p["upper"]) if p.get("upper") is not None else float(s.max())
            else:
                low_q = float(p.get("lower_quantile", 0.01))
                high_q = float(p.get("upper_quantile", 0.99))
                if not (0.0 <= low_q < high_q <= 1.0):
                    raise InvalidOperationError("Quantiles must satisfy 0 <= lower < upper <= 1.")
                lb = float(s.quantile(low_q))
                ub = float(s.quantile(high_q))
            if lb > ub:
                raise InvalidOperationError(f"Lower clip bound ({lb}) exceeds upper bound ({ub}) for '{c}'.")
            affected_records += int(((out[c] < lb) | (out[c] > ub)).sum())
            out[c] = out[c].clip(lower=lb, upper=ub)
            code_lines.append(f"df[{cr}] = df[{cr}].clip(lower={lb:.6g}, upper={ub:.6g})")

    elif operation == "to_numeric":
        _require_columns(df, cols)
        for c in cols:
            cr = safe_python_repr(c)
            out[c] = pd.to_numeric(out[c], errors="coerce")
            code_lines.append(f"df[{cr}] = pd.to_numeric(df[{cr}], errors='coerce')")

    elif operation == "one_hot_encode":
        _require_columns(df, cols)
        drop_first = bool(p.get("drop_first", False))
        for c in cols:
            if out[c].nunique(dropna=True) > 40:
                raise InvalidOperationError(
                    f"Column '{c}' has >40 unique categories; group rare categories first before One-Hot Encoding."
                )
        out = pd.get_dummies(out, columns=cols, drop_first=drop_first, dtype=int)
        code_lines.append(f"df = pd.get_dummies(df, columns={cols!r}, drop_first={drop_first}, dtype=int)")

    elif operation == "ordinal_encode":
        _require_columns(df, cols)
        if len(cols) != 1:
            raise InvalidOperationError("Select exactly one column for Ordinal Encoding with custom order.")
        col = cols[0]
        order = p.get("order")
        if not order or not isinstance(order, list):
            order = sorted(out[col].dropna().astype(str).unique().tolist())
        mapping = {str(label): idx for idx, label in enumerate(order)}
        cr = safe_python_repr(col)
        out[col] = out[col].map(lambda v: mapping.get(str(v), np.nan) if pd.notna(v) else np.nan)
        code_lines.append(f"_ord_map = {mapping!r}")
        code_lines.append(f"df[{cr}] = df[{cr}].astype(str).map(_ord_map)")

    elif operation in {"normalize_categories", "trim_whitespace", "case_normalize"}:
        _require_columns(df, cols)
        case_mode = p.get("case", "title") if operation != "trim_whitespace" else "none"
        for c in cols:
            cr = safe_python_repr(c)
            mask = out[c].notna()
            cleaned = out.loc[mask, c].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
            if operation == "normalize_categories" or operation == "case_normalize":
                if case_mode == "lower":
                    cleaned = cleaned.str.lower()
                elif case_mode == "upper":
                    cleaned = cleaned.str.upper()
                elif case_mode == "title":
                    cleaned = cleaned.str.title()
            out.loc[mask, c] = cleaned
            code_lines.append(f"_mask = df[{cr}].notna()")
            expr = f"df.loc[_mask, {cr}].astype(str).str.strip().str.replace(r'\\s+', ' ', regex=True)"
            if case_mode in {"lower", "upper", "title"} and operation != "trim_whitespace":
                expr += f".str.{case_mode}()"
            code_lines.append(f"df.loc[_mask, {cr}] = {expr}")

    elif operation == "replace_categories":
        _require_columns(df, cols)
        mapping = p.get("mapping")
        if not isinstance(mapping, dict) or not mapping:
            raise InvalidOperationError("Provide a non-empty category replacement mapping.")
        for c in cols:
            cr = safe_python_repr(c)
            out[c] = out[c].replace(mapping)
            code_lines.append(f"df[{cr}] = df[{cr}].replace({mapping!r})")

    elif operation == "rare_category_group":
        _require_columns(df, cols)
        min_freq = float(p.get("min_freq", 0.03))
        other_label = str(p.get("other_label", "Other"))
        if not (0.0 < min_freq < 0.5):
            raise InvalidOperationError("min_freq must be between 0 and 0.5.")
        for c in cols:
            cr = safe_python_repr(c)
            freqs = out[c].value_counts(normalize=True, dropna=True)
            rare_cats = freqs[freqs < min_freq].index.tolist()
            if rare_cats:
                out.loc[out[c].isin(rare_cats), c] = other_label
            code_lines.append(f"_freqs = df[{cr}].value_counts(normalize=True, dropna=True)")
            code_lines.append(f"_rare = _freqs[_freqs < {min_freq}].index")
            code_lines.append(f"df.loc[df[{cr}].isin(_rare), {cr}] = {other_label!r}")

    elif operation == "rename_columns":
        rename_map = p.get("rename_map")
        if not isinstance(rename_map, dict) or not rename_map:
            raise InvalidOperationError("Provide a column rename mapping.")
        _require_columns(df, list(rename_map.keys()))
        new_names = [str(v).strip() for v in rename_map.values()]
        if any(not n for n in new_names):
            raise InvalidOperationError("New column names cannot be blank.")
        out = out.rename(columns=rename_map)
        code_lines.append(f"df = df.rename(columns={rename_map!r})")

    elif operation == "remove_columns":
        _require_columns(df, cols)
        if len(cols) >= df.shape[1]:
            raise InvalidOperationError("Cannot remove every column from the dataset.")
        out = out.drop(columns=cols)
        code_lines.append(f"df = df.drop(columns={cols!r})")

    elif operation == "remove_rows":
        indices = sorted({int(i) for i in (p.get("row_indices") or []) if 0 <= int(i) < rows_before})
        if not indices:
            raise InvalidOperationError("Provide at least one valid row index to remove.")
        if len(indices) >= rows_before:
            raise InvalidOperationError("Cannot remove all rows from the dataset.")
        out = out.drop(index=indices).reset_index(drop=True)
        affected_records = len(indices)
        code_lines.append(f"df = df.drop(index={indices!r}).reset_index(drop=True)")

    elif operation == "change_dtype":
        _require_columns(df, cols)
        target_dtype = str(p.get("target_dtype", "string"))
        for c in cols:
            cr = safe_python_repr(c)
            if target_dtype == "float":
                out[c] = pd.to_numeric(out[c], errors="coerce").astype(float)
                code_lines.append(f"df[{cr}] = pd.to_numeric(df[{cr}], errors='coerce').astype(float)")
            elif target_dtype == "int":
                num = pd.to_numeric(out[c], errors="coerce")
                if num.isna().any():
                    out[c] = num.astype("Int64")
                    code_lines.append(f"df[{cr}] = pd.to_numeric(df[{cr}], errors='coerce').astype('Int64')")
                else:
                    out[c] = num.astype(int)
                    code_lines.append(f"df[{cr}] = pd.to_numeric(df[{cr}], errors='coerce').astype(int)")
            elif target_dtype == "string":
                out[c] = out[c].where(out[c].isna(), out[c].astype(str))
                code_lines.append(f"df[{cr}] = df[{cr}].where(df[{cr}].isna(), df[{cr}].astype(str))")
            elif target_dtype == "boolean":
                truthy = {"true", "1", "yes", "y"}
                falsy = {"false", "0", "no", "n"}
                def _to_bool(v: Any) -> Any:
                    if pd.isna(v):
                        return np.nan
                    s = str(v).strip().lower()
                    if s in truthy:
                        return True
                    if s in falsy:
                        return False
                    return np.nan
                out[c] = out[c].map(_to_bool)
                code_lines.append(f"df[{cr}] = df[{cr}].astype(str).str.lower().isin(['true', '1', 'yes'])")
            elif target_dtype == "datetime":
                out[c] = pd.to_datetime(out[c], errors="coerce", format="mixed")
                code_lines.append(f"df[{cr}] = pd.to_datetime(df[{cr}], errors='coerce')")
            else:
                raise InvalidOperationError(f"Unsupported target dtype '{target_dtype}'.")

    elif operation == "filter_records":
        _require_columns(df, cols)
        if len(cols) != 1:
            raise InvalidOperationError("Select exactly one column to filter on.")
        col = cols[0]
        cr = safe_python_repr(col)
        op = p.get("operator", "not_null")
        val = p.get("value")
        if op == "not_null":
            mask = out[col].notna()
            code_lines.append(f"df = df[df[{cr}].notna()].reset_index(drop=True)")
        elif op in {"==", "!=", ">", ">=", "<", "<="}:
            if val is None or val == "":
                raise InvalidOperationError("Provide a filter comparison value.")
            series = out[col]
            comp_val: Any = val
            if pd.api.types.is_numeric_dtype(series):
                try:
                    comp_val = float(val)
                except (TypeError, ValueError) as exc:
                    raise InvalidOperationError(f"Filter value '{val}' must be numeric for '{col}'.") from exc
            elif op in {">", ">=", "<", "<="}:
                raise InvalidOperationError(f"Operator '{op}' requires a numerical column.")
            ops_map = {
                "==": series == comp_val,
                "!=": series != comp_val,
                ">": series > comp_val,
                ">=": series >= comp_val,
                "<": series < comp_val,
                "<=": series <= comp_val,
            }
            mask = ops_map[op].fillna(False)
            code_lines.append(f"df = df[df[{cr}] {op} {comp_val!r}].reset_index(drop=True)")
        elif op == "contains":
            if val is None or val == "":
                raise InvalidOperationError("Provide a substring to match.")
            mask = out[col].astype(str).str.contains(str(val), case=False, na=False)
            code_lines.append(f"df = df[df[{cr}].astype(str).str.contains({str(val)!r}, case=False, na=False)].reset_index(drop=True)")
        else:
            raise InvalidOperationError(f"Unsupported filter operator '{op}'.")

        if mask.sum() == 0:
            raise InvalidOperationError("Filter matched 0 rows; aborted to avoid creating an empty dataset.")
        affected_records = int((~mask).sum())
        out = out[mask].reset_index(drop=True)

    elif operation == "replace_values":
        _require_columns(df, cols)
        old_val = p.get("old_value")
        new_val = p.get("new_value")
        if old_val is None:
            raise InvalidOperationError("Specify the value to replace.")
        for c in cols:
            cr = safe_python_repr(c)
            target_old: Any = old_val
            target_new: Any = new_val
            if pd.api.types.is_numeric_dtype(out[c]):
                try:
                    target_old = float(old_val)
                    if new_val is not None and new_val != "":
                        target_new = float(new_val)
                    else:
                        target_new = np.nan
                except (TypeError, ValueError):
                    pass
            out[c] = out[c].replace(target_old, target_new)
            code_lines.append(f"df[{cr}] = df[{cr}].replace({target_old!r}, {target_new!r})")

    elif operation == "convert_date_format":
        _require_columns(df, cols)
        fmt = str(p.get("output_format", "%Y-%m-%d"))
        for c in cols:
            cr = safe_python_repr(c)
            parsed = pd.to_datetime(out[c], errors="coerce", format="mixed")
            if parsed.notna().sum() == 0:
                raise InvalidOperationError(f"Column '{c}' could not be parsed as dates.")
            out[c] = parsed.dt.strftime(fmt)
            code_lines.append(f"df[{cr}] = pd.to_datetime(df[{cr}], errors='coerce').dt.strftime({fmt!r})")

    meta = OPERATION_METADATA[operation]
    rows_after, cols_after = out.shape
    preview = sanitize_for_json(
        {
            "operation": operation,
            "title": meta["title"],
            "explanation": meta["explanation"],
            "expected_impact": meta["expected_impact"],
            "columns": cols,
            "rows_before": int(rows_before),
            "rows_after": int(rows_after),
            "cols_before": int(cols_before),
            "cols_after": int(cols_after),
            "affected_records": int(affected_records),
            "original_sample": sanitize_dataframe_records(df.head(10)),
            "transformed_sample": sanitize_dataframe_records(out.head(10)),
            "python_code": "\n".join(code_lines),
        }
    )
    return out, preview, "\n".join(code_lines)
